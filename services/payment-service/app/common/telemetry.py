"""Optional OpenTelemetry setup. No-op unless OTEL_ENABLED=true."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def setup_telemetry(app, service_name: str, enabled: bool, endpoint: str, engine=None) -> None:
    if not enabled:
        return
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.instrumentation.pika import PikaInstrumentor
        from opentelemetry.instrumentation.requests import RequestsInstrumentor
        from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces")))
        trace.set_tracer_provider(provider)

        FastAPIInstrumentor.instrument_app(app, excluded_urls="health,ready,metrics")
        RequestsInstrumentor().instrument()
        PikaInstrumentor().instrument()
        if engine is not None:
            SQLAlchemyInstrumentor().instrument(engine=engine)
        logger.info("OpenTelemetry enabled", extra={"otlp_endpoint": endpoint})
    except Exception:  # noqa: BLE001 - telemetry must never break the service
        logger.exception("Failed to initialise OpenTelemetry; continuing without tracing")
