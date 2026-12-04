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


def test_client_key_prefers_api_key():
    request = Request(
        scope={
            "type": "http",
            "method": "GET",
            "path": "/api/repositories",
            "headers": [(b"x-api-key", b"k123")],
            "client": ("9.9.9.9", 1234),
        }
    )
    assert RateLimitMiddleware._client_key(request) == "apikey:k123"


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
