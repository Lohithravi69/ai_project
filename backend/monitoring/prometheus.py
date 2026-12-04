from __future__ import annotations

from typing import Any

from fastapi import Request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests handled.",
    labelnames=("method", "path", "status"),
)
http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds.",
    labelnames=("method", "path"),
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
)
http_requests_in_flight = Gauge(
    "http_requests_in_flight",
    "HTTP requests currently being processed.",
    labelnames=("method",),
)

scan_tasks_total = Counter(
    "scan_tasks_total",
    "Repository scan tasks by terminal status.",
    labelnames=("status",),
)
scan_tasks_in_flight = Gauge(
    "scan_tasks_in_flight",
    "Repository scan tasks currently running.",
)

entity_count = Gauge(
    "entity_count",
    "Persisted entity counts.",
    labelnames=("entity",),
)

task_events_total = Counter(
    "task_events_total",
    "Task events published on the live stream by type.",
    labelnames=("event_type",),
)

rate_limit_rejected_total = Counter(
    "rate_limit_rejected_total",
    "Requests rejected by the rate limiter.",
)


def observe_request(method: str, path: str, status_code: int, duration_ms: float) -> None:
    http_requests_total.labels(method=method, path=path, status=str(status_code)).inc()
    http_request_duration_seconds.labels(method=method, path=path).observe(duration_ms / 1000.0)


def set_entity_counts(**counts: int) -> None:
    for name, value in counts.items():
        entity_count.labels(entity=name).set(value)


def observe_task(status: str) -> None:
    scan_tasks_total.labels(status=status).inc()


def render_metrics() -> bytes:
    return generate_latest()


def prometheus_response() -> Response:
    return Response(content=render_metrics(), media_type=CONTENT_TYPE_LATEST)


class MetricsMiddleware(BaseHTTPMiddleware):
    """Record Prometheus HTTP metrics for every request."""

    async def dispatch(self, request: Request, call_next: Any):
        method = request.method
        path = request.url.path
        label = http_requests_in_flight.labels(method=method)
        label.inc()
        try:
            import time

            start = time.monotonic()
            response = await call_next(request)
            observe_request(method, path, response.status_code, (time.monotonic() - start) * 1000.0)
            return response
        finally:
            label.dec()
