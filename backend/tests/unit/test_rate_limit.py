from __future__ import annotations

from starlette.requests import Request

from backend.middleware.rate_limit import RateLimitMiddleware


def _limiter(max_requests=3, window=60):
    return RateLimitMiddleware(object(), max_requests=max_requests, window_seconds=window)


def test_in_memory_window_allows_under_limit():
    limiter = _limiter()
    now = 1000.0
    assert limiter._allow_memory("ip:1.2.3.4", now)
    assert limiter._allow_memory("ip:1.2.3.4", now + 1)
    assert limiter._allow_memory("ip:1.2.3.4", now + 2)


def test_in_memory_window_rejects_over_limit():
    limiter = _limiter()
    now = 1000.0
    for _ in range(3):
        assert limiter._allow_memory("ip:1.2.3.4", now)
    assert not limiter._allow_memory("ip:1.2.3.4", now + 5)
    # A different IP is unaffected.
    assert limiter._allow_memory("ip:5.6.7.8", now + 5)


def test_in_memory_window_expires():
    limiter = _limiter()
    now = 1000.0
    for _ in range(3):
        assert limiter._allow_memory("ip:1.2.3.4", now)
    # Past the window the bucket is drained and allows again.
    assert limiter._allow_memory("ip:1.2.3.4", now + 61)


def test_client_key_prefers_hashed_api_key():
    # Documented IMP-02 update: API keys are hashed before becoming rate-limit bucket keys.
    request = Request(
        scope={
            "type": "http",
            "method": "GET",
            "path": "/api/repositories",
            "headers": [(b"x-api-key", b"k123")],
            "client": ("9.9.9.9", 1234),
        }
    )
    key = RateLimitMiddleware._client_key(request)
    assert key.startswith("apikey:")
    assert "k123" not in key
    assert len(key) == len("apikey:") + 24


def test_auth_ip_key_ignores_forged_api_key_header():
    request = Request(
        scope={
            "type": "http",
            "method": "POST",
            "path": "/api/auth/login",
            "headers": [(b"x-api-key", b"spoofed")],
            "client": ("9.9.9.9", 1234),
        }
    )
    assert RateLimitMiddleware._ip_key(request) == "auth-ip:9.9.9.9"


def test_auth_rate_limit_blocks_after_auth_threshold():
    import asyncio
    from starlette.responses import JSONResponse

    limiter = RateLimitMiddleware(object(), max_requests=100, auth_max_requests=2, window_seconds=60)

    async def ok_next(_req):
        return JSONResponse({"ok": True})

    async def _hit(key_val: str):
        req = Request(
            scope={
                "type": "http",
                "method": "POST",
                "path": "/api/auth/login",
                "headers": [(b"x-api-key", key_val.encode("ascii"))],
                "client": ("10.0.0.5", 5000),
            }
        )
        return await limiter.dispatch(req, ok_next)

    assert asyncio.run(_hit("k1")).status_code == 200
    assert asyncio.run(_hit("k2")).status_code == 200
    assert asyncio.run(_hit("k3")).status_code == 429


def test_client_key_falls_back_to_ip():
    request = Request(
        scope={
            "type": "http",
            "method": "GET",
            "path": "/api/repositories",
            "headers": [],
            "client": ("9.9.9.9", 1234),
        }
    )
    assert RateLimitMiddleware._client_key(request) == "ip:9.9.9.9"
