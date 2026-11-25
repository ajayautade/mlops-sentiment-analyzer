"""
MLOps Sentiment Analyzer — FastAPI Application

A production-grade REST API serving a HuggingFace sentiment analysis model.
Includes health checks, batch predictions, Prometheus metrics, and model info.

Inference endpoints are plain `def` functions on purpose: FastAPI runs them in
its threadpool, so CPU-bound model calls never block the event loop (and
therefore never delay /health and /livez probe responses).
"""

import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from starlette.responses import Response

from app.config import Settings, settings as default_settings
from app.metrics import BATCH_SIZE, HTTP_REQUEST_DURATION_SECONDS, HTTP_REQUESTS_TOTAL
from app.model import (
    MODEL_TASK,
    SUPPORTED_LABELS,
    SentimentModel,
    model as default_model,
)
from app.schemas import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    HealthResponse,
    ModelInfoResponse,
    PredictionRequest,
    PredictionResponse,
    SentimentResult,
)
from app.security import RateLimiter, enforce_rate_limit, require_api_key

logger = logging.getLogger(__name__)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level, logging.INFO),
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def create_app(
    settings: Settings = default_settings,
    sentiment_model: Optional[SentimentModel] = None,
) -> FastAPI:
    """Build the FastAPI app. Tests pass their own settings and model."""
    _configure_logging(settings.log_level)
    model = sentiment_model or default_model

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.start_time = time.time()
        logger.info("Starting MLOps Sentiment Analyzer...")
        model.load()
        logger.info("Application ready to serve predictions!")
        yield
        logger.info("Shutting down MLOps Sentiment Analyzer...")

    app = FastAPI(
        title="MLOps Sentiment Analyzer",
        description=(
            "Production-grade AI sentiment analysis API. "
            "Deployed on AWS EKS with ArgoCD GitOps, Terraform IaC, "
            "and Prometheus/Grafana monitoring."
        ),
        version=settings.model_version,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )
    app.state.settings = settings
    app.state.model = model
    app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)
    app.state.start_time = 0.0

    if settings.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-API-Key"],
        )

    @app.middleware("http")
    async def record_http_metrics(request: Request, call_next):
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            route_path = getattr(route, "path", "unmatched")
            HTTP_REQUESTS_TOTAL.labels(
                method=request.method, route=route_path, status=str(status)
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=request.method, route=route_path
            ).observe(time.perf_counter() - start)

    if os.path.isdir(STATIC_DIR):
        app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    guards = [Depends(enforce_rate_limit), Depends(require_api_key)]

    # ──────────────────────── Predictions ────────────────────────

    @app.post(
        "/predict",
        response_model=PredictionResponse,
        tags=["Predictions"],
        dependencies=guards,
    )
    def predict(request: PredictionRequest):
        """
        Run sentiment analysis on a single text.

        Returns the predicted sentiment (POSITIVE/NEGATIVE),
        confidence score, and inference latency.
        """
        try:
            result = model.predict(request.text)
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=f"Model not ready: {e}")
        except Exception:
            logger.exception("Prediction failed")
            raise HTTPException(status_code=500, detail="Prediction failed")

        return PredictionResponse(
            text=request.text,
            sentiment=result["sentiment"],
            confidence=result["confidence"],
            model_name=settings.model_name,
            model_version=settings.model_version,
            latency_ms=result["latency_ms"],
        )

    @app.post(
        "/predict/batch",
        response_model=BatchPredictionResponse,
        tags=["Predictions"],
        dependencies=guards,
    )
    def predict_batch(request: BatchPredictionRequest):
        """
        Run sentiment analysis on a batch of texts (max 32) in one forward pass.

        More efficient than calling /predict multiple times.
        """
        BATCH_SIZE.set(len(request.texts))
        start_time = time.perf_counter()
        try:
            raw_results = model.predict_batch(request.texts)
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=f"Model not ready: {e}")
        except Exception:
            logger.exception("Batch prediction failed")
            raise HTTPException(status_code=500, detail="Batch prediction failed")
        total_latency_ms = (time.perf_counter() - start_time) * 1000

        return BatchPredictionResponse(
            results=[SentimentResult(**r) for r in raw_results],
            total_texts=len(raw_results),
            total_latency_ms=round(total_latency_ms, 2),
            model_name=settings.model_name,
            model_version=settings.model_version,
        )

    # ──────────────────────── Operations ────────────────────────

    @app.get("/health", response_model=HealthResponse, tags=["Operations"])
    async def health_check():
        """
        Readiness check: 200 only once the model is loaded, 503 otherwise.
        Used by the Kubernetes startup and readiness probes.
        """
        start = app.state.start_time
        uptime = time.time() - start if start > 0 else 0.0
        loaded = model.is_loaded

        return JSONResponse(
            status_code=200 if loaded else 503,
            content=HealthResponse(
                status="healthy" if loaded else "unhealthy",
                model_loaded=loaded,
                model_name=settings.model_name if loaded else None,
                model_version=settings.model_version,
                uptime_seconds=round(uptime, 2),
            ).model_dump(),
        )

    @app.get("/livez", tags=["Operations"])
    async def liveness():
        """Liveness check: the process and event loop are responsive."""
        return {"status": "alive"}

    @app.get("/model/info", response_model=ModelInfoResponse, tags=["Operations"])
    async def model_info():
        """Get detailed information about the currently loaded AI model."""
        if not model.is_loaded:
            raise HTTPException(status_code=503, detail="Model not loaded")

        return ModelInfoResponse(
            model_name=settings.model_name,
            model_revision=settings.model_revision,
            model_version=settings.model_version,
            model_task=MODEL_TASK,
            max_input_length=settings.max_input_length,
            supported_labels=SUPPORTED_LABELS,
            device=model.device,
            total_predictions=model.total_predictions,
        )

    @app.get("/metrics", tags=["Operations"], include_in_schema=False)
    async def metrics():
        """Prometheus metrics endpoint (scraped via the ServiceMonitor)."""
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    # ──────────────────────── General ────────────────────────

    @app.get("/api/info", tags=["General"])
    async def api_info():
        """Information endpoint with API metadata."""
        return {
            "service": "MLOps Sentiment Analyzer",
            "version": settings.model_version,
            "description": "AI-powered sentiment analysis API",
            "docs": "/docs",
            "health": "/health",
            "model_info": "/model/info",
            "auth_required": bool(settings.api_keys),
            "status": "running",
        }

    @app.get("/", tags=["General"])
    async def root():
        """Root endpoint serves the Web GUI."""
        index = os.path.join(STATIC_DIR, "index.html")
        if os.path.exists(index):
            return FileResponse(index)
        return await api_info()

    return app


app = create_app()
