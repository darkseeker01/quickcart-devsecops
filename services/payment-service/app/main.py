from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import api
from app.common.health import build_health_router
from app.common.logging import setup_logging
from app.common.messaging import check_rabbitmq
from app.common.metrics import router as metrics_router
from app.common.middleware import RequestContextMiddleware
from app.common.telemetry import setup_telemetry
from app.consumers import build_consumer
from app.dependencies import database, publisher, settings

setup_logging(settings.service_name, settings.log_level)


@asynccontextmanager
async def lifespan(_: FastAPI):
    consumer = build_consumer() if settings.consumer_enabled else None
    if consumer:
        consumer.start()
    yield
    if consumer:
        consumer.stop()
    publisher.close()


app = FastAPI(
    title="QuickCart Payment Service",
    version="1.0.0",
    description="Consumes order.created, simulates a charge, publishes payment.completed / payment.failed.",
    lifespan=lifespan,
)
app.add_middleware(RequestContextMiddleware, service_name=settings.service_name)
app.include_router(
    build_health_router({"database": database.ping, "rabbitmq": lambda: check_rabbitmq(settings.rabbitmq_url)})
)
app.include_router(metrics_router)
app.include_router(api.router)

setup_telemetry(
    app, settings.service_name, settings.otel_enabled, settings.otel_exporter_otlp_endpoint, database.engine
)
