# ──────────────────────────────────────────────────────────────
# MLOps Sentiment Analyzer — Multi-Stage Docker Build
# ──────────────────────────────────────────────────────────────
# Stage 1 (builder): virtualenv with CPU-only PyTorch + deps, and the
#                    pinned model revision baked into the HF cache
# Stage 2 (production): slim runtime, non-root numeric UID, offline model,
#                    read-only-root-filesystem compatible
# ──────────────────────────────────────────────────────────────

# ==================== Stage 1: Builder ====================
FROM python:3.12-slim-bookworm AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/opt/hf \
    PATH=/opt/venv/bin:$PATH

WORKDIR /build

# Compilers only in case a dependency has no prebuilt wheel; they never
# reach the production stage.
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc g++ && \
    rm -rf /var/lib/apt/lists/*

# CPU-only PyTorch first (~200MB instead of the ~2GB CUDA build — EKS nodes
# have no GPUs). The version comes from requirements.txt; inside a venv pip
# sees the +cpu build already satisfies `torch==X` and doesn't reinstall it.
RUN python -m venv /opt/venv
COPY requirements.txt .
RUN TORCH_VERSION=$(grep -E '^torch==' requirements.txt | cut -d= -f3) && \
    pip install "torch==${TORCH_VERSION}+cpu" --index-url https://download.pytorch.org/whl/cpu && \
    pip install -r requirements.txt && \
    python -c "import torch; assert torch.__version__.endswith('+cpu'), torch.__version__"

# Download the pinned model revision and verify it loads offline.
# app/config.py is the single source of truth for model name + revision.
COPY app/__init__.py app/config.py ./app/
COPY download_model.py .
RUN python download_model.py


# ==================== Stage 2: Production ====================
FROM python:3.12-slim-bookworm AS production

LABEL org.opencontainers.image.title="mlops-sentiment-analyzer" \
      org.opencontainers.image.description="MLOps Sentiment Analyzer — AI Model Serving API" \
      org.opencontainers.image.source="https://github.com/ajayautade/mlops-sentiment-analyzer" \
      org.opencontainers.image.authors="Ajay Autade"

# Numeric UID/GID so Kubernetes `runAsNonRoot` can verify it.
RUN groupadd --gid 10001 appuser && \
    useradd --uid 10001 --gid 10001 --home-dir /app --no-create-home \
            --shell /usr/sbin/nologin appuser

ENV PATH=/opt/venv/bin:$PATH \
    HF_HOME=/opt/hf \
    HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    PORT=8080

WORKDIR /app

# Everything stays root-owned and read-only for the app user.
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /opt/hf /opt/hf
COPY app/ ./app/

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

# --proxy-headers: trust X-Forwarded-For from the ALB so rate limiting keys
# on the real client IP. Safe because the Service is ClusterIP-only and all
# external traffic arrives through the load balancer.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
