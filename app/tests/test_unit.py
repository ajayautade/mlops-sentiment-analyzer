"""
Fast unit tests using a fake pipeline (no model download, no network).
"""

import threading
import time

import pytest

from app.config import Settings, load_settings
from app.security import RateLimiter
from app.tests.conftest import FakePipeline

# ──────────────────────── Model ────────────────────────


class TestSentimentModel:
    def test_predict_before_load_raises(self, make_model):
        with pytest.raises(RuntimeError):
            make_model().predict("hello")

    def test_load_is_idempotent(self):
        from app.model import SentimentModel

        calls = []

        def factory(s):
            calls.append(s)
            return FakePipeline()

        m = SentimentModel(Settings(), pipeline_factory=factory)
        m.load()
        m.load()
        assert len(calls) == 1
        assert m.is_loaded
        assert m.device == "cpu"

    def test_load_failure_propagates(self):
        from app.model import SentimentModel

        def factory(s):
            raise OSError("no network")

        m = SentimentModel(Settings(), pipeline_factory=factory)
        with pytest.raises(OSError):
            m.load()
        assert not m.is_loaded

    def test_predict_result_shape(self, make_model):
        m = make_model()
        m.load()
        result = m.predict("I love it")
        assert set(result) == {"sentiment", "confidence", "latency_ms"}
        assert result["sentiment"] == "POSITIVE"
        assert result["confidence"] == 0.9877

    def test_batch_uses_single_pipeline_call(self, make_model):
        pipe = FakePipeline()
        m = make_model(pipe, Settings(batch_size=4))
        m.load()
        results = m.predict_batch(["great", "awful", "meh"])
        assert pipe.calls == [(["great", "awful", "meh"], 4)]
        assert [r["text"] for r in results] == ["great", "awful", "meh"]
        assert [r["sentiment"] for r in results] == ["POSITIVE", "NEGATIVE", "NEGATIVE"]

    def test_prediction_counter(self, make_model):
        m = make_model()
        m.load()
        m.predict("a")
        m.predict_batch(["b", "c"])
        assert m.total_predictions == 3

    def test_inference_error_propagates(self, make_model):
        m = make_model(FakePipeline(fail=True))
        m.load()
        with pytest.raises(ValueError):
            m.predict("x")
        assert m.total_predictions == 0


# ──────────────────────── Config ────────────────────────


class TestSettings:
    def test_defaults(self, monkeypatch):
        for var in (
            "MODEL_NAME",
            "API_KEYS",
            "RATE_LIMIT_PER_MINUTE",
            "CORS_ALLOW_ORIGINS",
        ):
            monkeypatch.delenv(var, raising=False)
        s = load_settings()
        assert s.model_name.startswith("distilbert/")
        assert s.api_keys == frozenset()
        assert s.rate_limit_per_minute == 0
        assert s.cors_allow_origins == []

    def test_env_overrides(self, monkeypatch):
        monkeypatch.setenv("MODEL_NAME", "org/other-model")
        monkeypatch.setenv("API_KEYS", " k1, k2 ,")
        monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "30")
        monkeypatch.setenv("CORS_ALLOW_ORIGINS", "https://a.example,https://b.example")
        monkeypatch.setenv("LOG_LEVEL", "debug")
        s = load_settings()
        assert s.model_name == "org/other-model"
        assert s.api_keys == frozenset({"k1", "k2"})
        assert s.rate_limit_per_minute == 30
        assert s.cors_allow_origins == ["https://a.example", "https://b.example"]
        assert s.log_level == "DEBUG"

    def test_invalid_int_raises(self, monkeypatch):
        monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "lots")
        with pytest.raises(ValueError, match="RATE_LIMIT_PER_MINUTE"):
            load_settings()


# ──────────────────────── Rate limiter ────────────────────────


class TestRateLimiter:
    def test_disabled_when_zero(self):
        limiter = RateLimiter(0)
        assert all(limiter.check("ip") is None for _ in range(1000))

    def test_limits_per_key_and_resets_each_window(self):
        now = [120.0]
        limiter = RateLimiter(2, clock=lambda: now[0])
        assert limiter.check("a") is None
        assert limiter.check("a") is None
        assert limiter.check("a") == 60  # blocked until the next window
        assert limiter.check("b") is None  # other clients unaffected
        now[0] = 150.0
        assert limiter.check("a") == 30
        now[0] = 180.0  # new window
        assert limiter.check("a") is None


# ──────────────────────── API ────────────────────────


class TestApi:
    def test_predict(self, make_client):
        r = make_client().post("/predict", json={"text": "I love this"})
        assert r.status_code == 200
        body = r.json()
        assert body["sentiment"] == "POSITIVE"
        assert body["model_name"] == Settings().model_name
        assert body["timestamp"].endswith(("Z", "+00:00"))

    def test_batch(self, make_client):
        r = make_client().post("/predict/batch", json={"texts": ["great", "bad"]})
        assert r.status_code == 200
        body = r.json()
        assert body["total_texts"] == 2
        assert [x["sentiment"] for x in body["results"]] == ["POSITIVE", "NEGATIVE"]

    @pytest.mark.parametrize(
        "payload",
        [
            {"texts": []},
            {"texts": ["ok", ""]},
            {"texts": ["x"] * 33},
            {"texts": ["x" * 5001]},
        ],
    )
    def test_batch_validation(self, make_client, payload):
        assert make_client().post("/predict/batch", json=payload).status_code == 422

    def test_inference_failure_returns_generic_500(self, make_client):
        client = make_client(pipeline=FakePipeline(fail=True))
        r = client.post("/predict", json={"text": "x"})
        assert r.status_code == 500
        assert (
            r.json()["detail"] == "Prediction failed"
        )  # no internal error text leaked

    def test_health_is_503_until_model_loaded(self, make_client):
        client = make_client(start=False)  # lifespan not run -> model not loaded
        r = client.get("/health")
        assert r.status_code == 503
        assert r.json()["model_loaded"] is False
        assert client.get("/livez").status_code == 200
        assert client.post("/predict", json={"text": "x"}).status_code == 503

    def test_model_info_includes_revision(self, make_client):
        body = make_client().get("/model/info").json()
        assert body["model_revision"] == Settings().model_revision

    def test_http_metrics_use_route_template(self, make_client):
        client = make_client()
        client.post("/predict", json={"text": "great"})
        text = client.get("/metrics").text
        assert (
            'http_requests_total{method="POST",route="/predict",status="200"}' in text
        )

    def test_inference_does_not_block_event_loop(self, make_client):
        client = make_client(pipeline=FakePipeline(delay=1.5))
        t = threading.Thread(
            target=client.post, args=("/predict",), kwargs={"json": {"text": "x"}}
        )
        t.start()
        time.sleep(0.2)  # let the slow request start
        start = time.perf_counter()
        assert client.get("/livez").status_code == 200
        assert time.perf_counter() - start < 1.0
        t.join()


class TestApiKeyAuth:
    def test_open_when_no_keys_configured(self, make_client):
        assert make_client().post("/predict", json={"text": "x"}).status_code == 200

    def test_rejects_missing_or_wrong_key(self, make_client):
        client = make_client(Settings(api_keys=frozenset({"secret"})))
        assert client.post("/predict", json={"text": "x"}).status_code == 401
        r = client.post("/predict", json={"text": "x"}, headers={"X-API-Key": "nope"})
        assert r.status_code == 401
        assert client.post("/predict/batch", json={"texts": ["x"]}).status_code == 401

    def test_accepts_valid_key(self, make_client):
        client = make_client(Settings(api_keys=frozenset({"k1", "k2"})))
        r = client.post("/predict", json={"text": "x"}, headers={"X-API-Key": "k2"})
        assert r.status_code == 200

    def test_ops_endpoints_stay_open(self, make_client):
        client = make_client(Settings(api_keys=frozenset({"secret"})))
        for path in ("/health", "/livez", "/metrics", "/model/info", "/"):
            assert client.get(path).status_code == 200, path


class TestRateLimitingApi:
    def test_returns_429_with_retry_after(self, make_client):
        client = make_client(Settings(rate_limit_per_minute=2))
        # Freeze the clock so the test can't straddle a window boundary.
        client.app.state.rate_limiter = RateLimiter(2, clock=lambda: 30.0)
        assert client.post("/predict", json={"text": "x"}).status_code == 200
        assert client.post("/predict", json={"text": "x"}).status_code == 200
        r = client.post("/predict", json={"text": "x"})
        assert r.status_code == 429
        assert 1 <= int(r.headers["Retry-After"]) <= 60
        assert client.get("/health").status_code == 200  # probes never limited


class TestCors:
    def test_no_cors_headers_by_default(self, make_client):
        r = make_client().get("/api/info", headers={"Origin": "https://evil.example"})
        assert "access-control-allow-origin" not in r.headers

    def test_configured_origin_allowed(self, make_client):
        client = make_client(Settings(cors_allow_origins=["https://app.example"]))
        r = client.get("/api/info", headers={"Origin": "https://app.example"})
        assert r.headers["access-control-allow-origin"] == "https://app.example"
