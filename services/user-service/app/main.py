from fastapi import FastAPI

from app import api
from app.common.health import build_health_router
from app.common.logging import setup_logging
from app.common.metrics import router as metrics_router
from app.common.middleware import RequestContextMiddleware
from app.common.telemetry import setup_telemetry
from app.dependencies import database, settings

setup_logging(settings.service_name, settings.log_level)

app = FastAPI(
    title="QuickCart User Service",
    version="1.0.0",
    description="Registration, login (JWT issuance) and user profile.",
)
app.add_middleware(RequestContextMiddleware, service_name=settings.service_name)
app.include_router(build_health_router({"database": database.ping}))
app.include_router(metrics_router)
app.include_router(api.router)

setup_telemetry(
    app, settings.service_name, settings.otel_enabled, settings.otel_exporter_otlp_endpoint, database.engine
)
