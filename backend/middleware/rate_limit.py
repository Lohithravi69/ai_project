from __future__ import annotations

import hashlib
import time
import weakref
from collections import defaultdict, deque
from typing import Any

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from backend.monitoring.prometheus import rate_limit_rejected_total

_REDIS_RETRY_BACKOFF_SECONDS = 30.0
_MAX_MEMORY_BUCKETS = 10_000


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Distributed fixed-window rate limiter backed by Redis.

    Falls back to an in-process bounded limiter when Redis is unavailable or
    disabled, and periodically retries Redis after transient outages.
    """

    _instances: weakref.WeakSet[RateLimitMiddleware] = weakref.WeakSet()

    def __init__(
        self,
        app,
        max_requests: int = 120,
        window_seconds: int = 60,
        redis_url: str = "",
        redis_enabled: bool = True,
        auth_max_requests: int = 20,
    ) -> None:
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.redis_url = redis_url
        self.redis_enabled = redis_enabled
        self.auth_max_requests = min(max_requests, auth_max_requests)
        self._redis: Any = None
        self._redis_retry_after: float = 0.0
        self._requests: dict[str, deque[float]] = defaultdict(deque)
        RateLimitMiddleware._instances.add(self)

    @classmethod
    def reset_all(cls) -> None:
        for instance in list(cls._instances):
            instance._requests.clear()

    async def _get_redis(self):
        if not self.redis_enabled or not self.redis_url:
            return None
        now = time.monotonic()
        if self._redis is None and now >= self._redis_retry_after:
            try:
                from redis.asyncio import Redis

                client = Redis.from_url(self.redis_url, socket_connect_timeout=1, socket_timeout=1)
                await client.ping()
                self._redis = client
            except Exception:
                self._redis = None
                self._redis_retry_after = now + _REDIS_RETRY_BACKOFF_SECONDS
        return self._redis

    async def _allow_redis(self, key: str, now: float, *, limit: int | None = None) -> bool:
        effective_limit = self.max_requests if limit is None else limit
        redis = await self._get_redis()
        if redis is None:
            return self._allow_memory(key, now, limit=effective_limit)
        try:
            bucket = f"rate_limit:{key}:{int(now // self.window_seconds)}"
            count = await redis.incr(bucket)
            if count == 1:
                await redis.expire(bucket, self.window_seconds)
            return count <= effective_limit
        except Exception:
            self._redis = None
            self._redis_retry_after = time.monotonic() + _REDIS_RETRY_BACKOFF_SECONDS
            return self._allow_memory(key, now, limit=effective_limit)

    def _allow_memory(self, key: str, now: float, *, limit: int | None = None) -> bool:
        effective_limit = self.max_requests if limit is None else limit
        if len(self._requests) > _MAX_MEMORY_BUCKETS:
            stale = [
                k for k, dq in self._requests.items()
                if not dq or (now - dq[-1] > self.window_seconds)
            ]
            for k in stale:
                del self._requests[k]
        bucket = self._requests[key]
        while bucket and now - bucket[0] > self.window_seconds:
            bucket.popleft()
        if len(bucket) >= effective_limit:
            return False
        bucket.append(now)
        return True

    @staticmethod
    def _client_key(request: Request) -> str:
        api_key = request.headers.get("x-api-key")
        if api_key:
            digest = hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:24]
            return f"apikey:{digest}"
        return f"ip:{(request.client.host if request.client else 'unknown')}"

    @staticmethod
    def _ip_key(request: Request) -> str:
        return f"auth-ip:{(request.client.host if request.client else 'unknown')}"

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/health") or path.startswith("/api/health"):
            return await call_next(request)

        now = time.time()
        if path.startswith("/api/auth/"):
            allowed = await self._allow_redis(self._ip_key(request), now, limit=self.auth_max_requests)
        else:
            allowed = await self._allow_redis(self._client_key(request), now)

        if not allowed:
            rate_limit_rejected_total.inc()
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
            )

        return await call_next(request)
