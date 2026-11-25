"""
Request guards for the prediction endpoints: per-client rate limiting and
optional API-key authentication. Both are off unless configured
(RATE_LIMIT_PER_MINUTE > 0, API_KEYS non-empty).

The rate limiter is in-memory and per pod, so the effective cluster-wide
limit is roughly RATE_LIMIT_PER_MINUTE x replicas.
"""

import hmac
import math
import threading
import time
from typing import Callable, Optional

from fastapi import HTTPException, Request, Security
from fastapi.security import APIKeyHeader

from app.metrics import REQUESTS_REJECTED_TOTAL

WINDOW_SECONDS = 60


class RateLimiter:
    """Fixed-window counter per client key. Memory is bounded to one window."""

    def __init__(
        self, limit_per_minute: int, clock: Callable[[], float] = time.monotonic
    ):
        self.limit = limit_per_minute
        self._clock = clock
        self._window = -1
        self._counts: dict[str, int] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> Optional[int]:
        """Count a request. Returns None if allowed, else seconds until retry."""
        if self.limit <= 0:
            return None
        now = self._clock()
        window = int(now // WINDOW_SECONDS)
        with self._lock:
            if window != self._window:
                self._window = window
                self._counts.clear()
            count = self._counts.get(key, 0) + 1
            self._counts[key] = count
        if count > self.limit:
            return max(1, math.ceil((window + 1) * WINDOW_SECONDS - now))
        return None


async def enforce_rate_limit(request: Request) -> None:
    limiter: RateLimiter = request.app.state.rate_limiter
    client = request.client.host if request.client else "unknown"
    retry_after = limiter.check(client)
    if retry_after is not None:
        REQUESTS_REJECTED_TOTAL.labels(reason="rate_limited").inc()
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )


_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(
    request: Request, api_key: Optional[str] = Security(_api_key_header)
) -> None:
    valid_keys = request.app.state.settings.api_keys
    if not valid_keys:
        return
    # Compare against every key in constant time to avoid timing leaks.
    supplied = (api_key or "").encode()
    matched = False
    for key in valid_keys:
        matched |= hmac.compare_digest(supplied, key.encode())
    if not matched:
        REQUESTS_REJECTED_TOTAL.labels(reason="unauthorized").inc()
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid API key",
            headers={"WWW-Authenticate": "ApiKey"},
        )
