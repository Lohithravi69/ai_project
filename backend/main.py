from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.auth import router as auth_router
from backend.api.deployment import router as deployment_router
from backend.api.files import router as files_router
from backend.api.health import router as health_router
from backend.api.metrics import router as metrics_router
from backend.api.router import router as api_router
from backend.api.stream import router as stream_router
from backend.api.v2.chat_rag import router as chat_rag_router
from backend.api.v2.search import router as search_router
from backend.api.v2.repository_analyze import router as analyze_router
from backend.api.v2.project_graph import router as project_graph_router
from backend.api.v2.memory import router as memory_router
from backend.api.v2.observability import router as observability_router
from backend.api.v2.project_health import router as project_health_router
from backend.api.v3.phase3 import router as phase3_router
from backend.api.v4.router import router as phase4_router
from backend.api.v5.router import router as phase5_router
from backend.api.v6.router import router as phase6_router
from backend.api.v7.router import router as phase7_router
from backend.api.webhooks import router as webhooks_router
from backend.config import get_settings
from backend.database.migrate import run_migrations
from backend.database.session import engine
from backend.middleware.rate_limit import RateLimitMiddleware
from backend.middleware.security_headers import SecurityHeadersMiddleware
from backend.monitoring.logging import configure_logging
from backend.monitoring.otel import init_otel, instrument_fastapi
from backend.monitoring.prometheus import MetricsMiddleware
from backend.security.deps import get_current_user
from backend.services.runtime_guard import RuntimeGuard

settings = get_settings()

_AUTHED = [Depends(get_current_user)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    await asyncio.to_thread(run_migrations)
    init_otel(settings.otel_service_name, settings.otel_exporter_endpoint)
    instrument_fastapi(app)
    guard = RuntimeGuard(settings)
    await guard.snapshot(engine)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    RateLimitMiddleware,
    max_requests=settings.rate_limit_max_requests,
    window_seconds=settings.rate_limit_window_seconds,
    redis_url=settings.redis_url,
    redis_enabled=settings.rate_limit_redis_enabled,
)
app.add_middleware(MetricsMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ] + [origin.strip() for origin in settings.backend_cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Requested-With"],
)
app.include_router(health_router)
app.include_router(metrics_router)
app.include_router(auth_router)
app.include_router(webhooks_router)
app.include_router(stream_router)
app.include_router(api_router, dependencies=_AUTHED)
app.include_router(chat_rag_router, dependencies=_AUTHED)
app.include_router(search_router, dependencies=_AUTHED)
app.include_router(analyze_router, dependencies=_AUTHED)
app.include_router(project_graph_router, dependencies=_AUTHED)
app.include_router(memory_router, dependencies=_AUTHED)
app.include_router(observability_router, dependencies=_AUTHED)
app.include_router(project_health_router, dependencies=_AUTHED)
app.include_router(files_router, dependencies=_AUTHED)
app.include_router(deployment_router, dependencies=_AUTHED)
app.include_router(phase3_router, dependencies=_AUTHED)
app.include_router(phase4_router, dependencies=_AUTHED)
app.include_router(phase5_router, dependencies=_AUTHED)
app.include_router(phase6_router, dependencies=_AUTHED)
app.include_router(phase7_router, dependencies=_AUTHED)
