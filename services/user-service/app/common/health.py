"""Liveness/readiness router factory."""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import APIRouter
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


def build_health_router(checks: dict[str, Callable[[], None]]) -> APIRouter:
    router = APIRouter(tags=["ops"])

    @router.get("/health")
    def health() -> dict[str, str]:
        """Liveness: the process is up. Never touches dependencies."""
        return {"status": "ok"}

    @router.get("/ready")
    def ready() -> JSONResponse:
        """Readiness: every dependency must respond, otherwise 503."""
        results: dict[str, str] = {}
        ok = True
        for name, check in checks.items():
            try:
                check()
                results[name] = "ok"
            except Exception as exc:  # noqa: BLE001
                ok = False
                results[name] = f"error: {type(exc).__name__}"
                logger.warning("readiness check failed", extra={"dependency": name, "error": repr(exc)})
        return JSONResponse(
            status_code=200 if ok else 503,
            content={"status": "ready" if ok else "not_ready", "checks": results},
        )

    return router
