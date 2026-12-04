from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Any

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from backend.monitoring.prometheus import rate_limit_rejected_total


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Distributed fixed-window rate limiter backed by Redis.

    Falls back to an in-process per-IP limiter when Redis is unavailable or
    disabled, so local development keeps working without extra infrastructure.
    """

    def __init__(
        self,
        app,
        max_requests: int = 120,
        window_seconds: int = 60,
        redis_url: str = "",
        redis_enabled: bool = True,
    ) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.redis_url = redis_url
        self.redis_enabled = redis_enabled
        self._redis: Any = None
        self._redis_failed = False
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    async def _get_redis(self):
        if not self.redis_enabled or not self.redis_url:
            return None
        if self._redis is None and not self._redis_failed:
            try:
                from redis.asyncio import Redis

                client = Redis.from_url(self.redis_url, socket_connect_timeout=1, socket_timeout=1)
                await client.ping()
                self._redis = client
            except Exception:
                self._redis_failed = True
                self._redis = None
        return self._redis

    async def _allow_redis(self, key: str, now: float) -> bool:
        redis = await self._get_redis()
        if redis is None:
            return self._allow_memory(key, now)
        try:
            bucket = f"rate_limit:{key}:{int(now // self.window_seconds)}"
            count = await redis.incr(bucket)
            if count == 1:
                await redis.expire(bucket, self.window_seconds)
            return count <= self.max_requests
        except Exception:
            return self._allow_memory(key, now)

    def _allow_memory(self, key: str, now: float) -> bool:
        bucket = self._requests[key]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True

    @staticmethod
    def _client_key(request: Request) -> str:
        api_key = request.headers.get("x-api-key")
        if api_key:
            return f"apikey:{api_key}"
        return f"ip:{(request.client.host if request.client else 'unknown')}"

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if (
            path.startswith("/health")
            or path.startswith("/api/health")
            or path.startswith("/api/metrics")
        ):
            return await call_next(request)

        if not await self._allow_redis(self._client_key(request), time.monotonic()):
            rate_limit_rejected_total.inc()
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
            )

        return await call_next(request)
