"""
AI model loading and inference logic.

`SentimentModel` wraps a HuggingFace text-classification pipeline, records
Prometheus metrics, and serialises inference behind a lock so concurrent
requests (served from FastAPI's threadpool) never share the pipeline at once.
The app uses the module-level `model` instance; tests can build their own
instance with a fake `pipeline_factory`.
"""

import logging
import threading
import time
from typing import Any, Callable, Optional

from app.config import Settings, settings as default_settings
from app.metrics import (
    MODEL_INFO,
    MODEL_LOAD_TIME_SECONDS,
    MODEL_READY,
    PREDICTION_CONFIDENCE,
    PREDICTION_ERRORS_TOTAL,
    PREDICTION_LATENCY_SECONDS,
    PREDICTION_REQUESTS_TOTAL,
    REQUEST_TEXT_LENGTH,
)

logger = logging.getLogger(__name__)

MODEL_TASK = "sentiment-analysis"
SUPPORTED_LABELS = ["POSITIVE", "NEGATIVE"]

PipelineFactory = Callable[[Settings], Any]


def _huggingface_pipeline(s: Settings) -> Any:
    # Imported lazily so unit tests with a fake pipeline skip the heavy import.
    from transformers import pipeline

    return pipeline(
        task=MODEL_TASK,
        model=s.model_name,
        revision=s.model_revision,
        truncation=True,
        max_length=s.max_input_length,
    )


class SentimentModel:
    """Lifecycle, inference and metrics for the sentiment model."""

    def __init__(
        self,
        settings: Settings = default_settings,
        pipeline_factory: Optional[PipelineFactory] = None,
    ) -> None:
        self._settings = settings
        self._pipeline_factory = pipeline_factory or _huggingface_pipeline
        self._pipeline: Any = None
        self._load_time = 0.0
        self._total_predictions = 0
        self._load_lock = threading.Lock()
        self._inference_lock = threading.Lock()
        self._stats_lock = threading.Lock()

    # ──────────────────────── Lifecycle ────────────────────────

    def load(self) -> None:
        """Load the model. Safe to call more than once."""
        with self._load_lock:
            if self._pipeline is not None:
                logger.info("Model already loaded, skipping.")
                return

            s = self._settings
            logger.info(f"Loading model: {s.model_name} @ {s.model_revision} ...")
            start_time = time.perf_counter()

            try:
                pipe = self._pipeline_factory(s)
            except Exception as e:
                MODEL_READY.set(0)
                PREDICTION_ERRORS_TOTAL.labels(error_type="model_load_failure").inc()
                logger.error(f"Failed to load model: {e}")
                raise

            self._load_time = time.perf_counter() - start_time
            self._pipeline = pipe

            MODEL_LOAD_TIME_SECONDS.set(self._load_time)
            MODEL_READY.set(1)
            MODEL_INFO.info(
                {
                    "name": s.model_name,
                    "revision": s.model_revision,
                    "version": s.model_version,
                    "task": MODEL_TASK,
                    "device": self.device,
                }
            )
            logger.info(
                f"Model loaded successfully in {self._load_time:.2f}s on device: {self.device}"
            )

    # ──────────────────────── Inference ────────────────────────

    def predict(self, text: str) -> dict:
        """
        Run sentiment analysis on a single text.

        Returns:
            dict with keys: sentiment, confidence, latency_ms
        """
        result = self._infer([text], endpoint="/predict")[0]
        del result["text"]
        return result

    def predict_batch(self, texts: list[str]) -> list[dict]:
        """
        Run sentiment analysis on several texts in one batched forward pass.

        Returns:
            List of dicts with keys: text, sentiment, confidence, latency_ms
            (latency_ms is the batch latency amortised per text).
        """
        return self._infer(texts, endpoint="/predict/batch")

    def _infer(self, texts: list[str], endpoint: str) -> list[dict]:
        if self._pipeline is None:
            raise RuntimeError("Model is not loaded. Call load() first.")
        if not texts:
            return []

        for text in texts:
            REQUEST_TEXT_LENGTH.observe(len(text))

        start_time = time.perf_counter()
        try:
            with self._inference_lock:
                raw = self._pipeline(texts, batch_size=self._settings.batch_size)
        except Exception as e:
            PREDICTION_ERRORS_TOTAL.labels(error_type="inference_failure").inc()
            PREDICTION_REQUESTS_TOTAL.labels(sentiment="unknown", status="error").inc(
                len(texts)
            )
            logger.error(f"Inference error: {e}")
            raise

        latency = time.perf_counter() - start_time
        PREDICTION_LATENCY_SECONDS.labels(endpoint=endpoint).observe(latency)
        per_text_ms = round(latency * 1000 / len(texts), 2)

        results = []
        for text, item in zip(texts, raw):
            sentiment = item["label"]
            confidence = round(float(item["score"]), 4)
            PREDICTION_CONFIDENCE.observe(confidence)
            PREDICTION_REQUESTS_TOTAL.labels(
                sentiment=sentiment, status="success"
            ).inc()
            results.append(
                {
                    "text": text,
                    "sentiment": sentiment,
                    "confidence": confidence,
                    "latency_ms": per_text_ms,
                }
            )

        with self._stats_lock:
            self._total_predictions += len(results)
        return results

    # ──────────────────────── Properties ────────────────────────

    @property
    def is_loaded(self) -> bool:
        return self._pipeline is not None

    @property
    def device(self) -> str:
        if self._pipeline is not None:
            return str(self._pipeline.device)
        return "not loaded"

    @property
    def total_predictions(self) -> int:
        return self._total_predictions

    @property
    def load_time(self) -> float:
        return self._load_time

    @property
    def settings(self) -> Settings:
        return self._settings


# Module-level instance used by the FastAPI app
model = SentimentModel()
