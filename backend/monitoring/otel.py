from __future__ import annotations

from logging import getLogger

logger = getLogger(__name__)

_trace_instrumented = False


def init_otel(service_name: str, endpoint: str | None = None) -> bool:
    """Initialise OpenTelemetry tracing.

    Returns True when tracing is enabled. When no OTLP endpoint is configured the
    instrumentation is skipped entirely (no-op) so local dev stays zero-overhead.
    """
    global _trace_instrumented

    if not endpoint:
        return False
    if _trace_instrumented:
        return True

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True)))
        trace.set_tracer_provider(provider)

        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

        FastAPIInstrumentor().instrument()
        HTTPXClientInstrumentor().instrument()

        _trace_instrumented = True
        logger.info("OpenTelemetry tracing enabled (endpoint=%s)", endpoint)
        return True
    except Exception as exc:  # pragma: no cover - defensive; exporter errors should not crash the app
        logger.warning("OpenTelemetry init failed, tracing disabled: %s", exc)
        return False


def instrument_fastapi(app) -> None:
    """Attach request spans for an already-created FastAPI app when tracing is on."""
    if not _trace_instrumented:
        return
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        FastAPIInstrumentor.instrument_app(app)
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to instrument FastAPI app: %s", exc)
