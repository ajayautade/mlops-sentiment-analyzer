"""
Shared fixtures. Unit tests use `FakePipeline` so they run in milliseconds and
need no network; tests marked `integration` load the real HuggingFace model.
"""

import time

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.model import SentimentModel

POSITIVE_WORDS = ("love", "great", "amazing", "fantastic", "happy")


class FakePipeline:
    """Stands in for a transformers text-classification pipeline."""

    device = "cpu"

    def __init__(self, delay: float = 0.0, fail: bool = False):
        self.delay = delay
        self.fail = fail
        self.calls: list[tuple[list[str], int]] = []

    def __call__(self, texts, batch_size=1):
        self.calls.append((list(texts), batch_size))
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise ValueError("boom")
        return [
            {
                "label": (
                    "POSITIVE"
                    if any(w in t.lower() for w in POSITIVE_WORDS)
                    else "NEGATIVE"
                ),
                "score": 0.98765,
            }
            for t in texts
        ]


@pytest.fixture
def fake_pipeline():
    return FakePipeline()


@pytest.fixture
def make_model():
    def _make(pipeline=None, settings=None):
        pipe = pipeline or FakePipeline()
        return SentimentModel(settings or Settings(), pipeline_factory=lambda s: pipe)

    return _make


@pytest.fixture
def make_client(make_model):
    """Build a TestClient around a fresh app with a fake model."""
    clients = []

    def _make(settings=None, pipeline=None, start=True):
        settings = settings or Settings()
        app = create_app(settings, make_model(pipeline, settings))
        client = TestClient(app)
        if start:
            client.__enter__()  # runs the lifespan, i.e. loads the model
            clients.append(client)
        return client

    yield _make
    for c in clients:
        c.__exit__(None, None, None)
