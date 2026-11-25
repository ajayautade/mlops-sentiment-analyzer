"""
Runtime configuration, read from environment variables.

In Kubernetes these come from k8s/configmap.yaml (and the optional
sentiment-analyzer-secrets Secret); locally they fall back to the defaults below.
"""

import os
from dataclasses import dataclass, field

DEFAULT_MODEL_NAME = "distilbert/distilbert-base-uncased-finetuned-sst-2-english"
# Pinned HuggingFace commit so every build serves byte-identical weights.
DEFAULT_MODEL_REVISION = "714eb0fa89d2f80546fda750413ed43d93601a13"


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError as e:
        raise ValueError(
            f"Environment variable {name} must be an integer, got {raw!r}"
        ) from e


@dataclass(frozen=True)
class Settings:
    model_name: str = DEFAULT_MODEL_NAME
    model_revision: str = DEFAULT_MODEL_REVISION
    model_version: str = "1.0.0"
    max_input_length: int = 512
    batch_size: int = 8
    log_level: str = "INFO"
    app_env: str = "development"
    cors_allow_origins: list[str] = field(default_factory=list)
    api_keys: frozenset[str] = field(default_factory=frozenset)
    rate_limit_per_minute: int = 0  # 0 disables rate limiting


def load_settings() -> Settings:
    return Settings(
        model_name=os.getenv("MODEL_NAME", DEFAULT_MODEL_NAME),
        model_revision=os.getenv("MODEL_REVISION", DEFAULT_MODEL_REVISION),
        model_version=os.getenv("APP_VERSION", "1.0.0"),
        max_input_length=_int("MAX_INPUT_LENGTH", 512),
        batch_size=_int("INFERENCE_BATCH_SIZE", 8),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        app_env=os.getenv("APP_ENV", "development"),
        cors_allow_origins=_csv(os.getenv("CORS_ALLOW_ORIGINS", "")),
        api_keys=frozenset(_csv(os.getenv("API_KEYS", ""))),
        rate_limit_per_minute=_int("RATE_LIMIT_PER_MINUTE", 0),
    )


settings = load_settings()
