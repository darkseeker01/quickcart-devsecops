"""Pure-ASGI middleware: correlation id, Prometheus HTTP metrics and access logging."""

from __future__ import annotations

import logging
import time

from app.common.correlation import (
    CORRELATION_HEADER,
    new_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)
from app.common.metrics import HTTP_LATENCY, HTTP_REQUESTS

logger = logging.getLogger("http.access")
_SKIP_ACCESS_LOG = {"/health", "/ready", "/metrics"}


class RequestContextMiddleware:
    def __init__(self, app, service_name: str) -> None:
        self.app = app
        self.service_name = service_name

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        cid = headers.get(CORRELATION_HEADER.lower()) or new_correlation_id()
        token = set_correlation_id(cid)
        start = time.perf_counter()
        status_code = 500

        async def send_wrapper(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (CORRELATION_HEADER.lower().encode(), cid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed = time.perf_counter() - start
            route = scope.get("route")
            # Use the route template (e.g. /orders/{order_id}) to keep label cardinality bounded.
            path = getattr(route, "path_format", None) or getattr(route, "path", None) or "unmatched"
            method = scope.get("method", "GET")
            HTTP_REQUESTS.labels(self.service_name, method, path, str(status_code)).inc()
            HTTP_LATENCY.labels(self.service_name, method, path).observe(elapsed)
            if scope.get("path") not in _SKIP_ACCESS_LOG:
                logger.info(
                    "request completed",
                    extra={
                        "http_method": method,
                        "http_path": scope.get("path"),
                        "http_route": path,
                        "http_status": status_code,
                        "duration_ms": round(elapsed * 1000, 2),
                    },
                )
            reset_correlation_id(token)
