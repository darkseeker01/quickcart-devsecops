"""HTTP client for product-service stock operations (propagates the correlation id)."""

from __future__ import annotations

import logging
import time
from decimal import Decimal
from typing import Any

import requests

from app.common.correlation import outbound_headers

logger = logging.getLogger(__name__)


class ProductNotFound(Exception):
    pass


class OutOfStock(Exception):
    pass


class ProductServiceError(Exception):
    pass


class ProductClient:
    def __init__(self, base_url: str, internal_token: str, timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.internal_token = internal_token
        self.timeout = timeout
        self.session = requests.Session()

    def _post(self, path: str, payload: dict[str, Any]) -> requests.Response:
        headers = {"X-Internal-Token": self.internal_token, **outbound_headers()}
        try:
            return self.session.post(f"{self.base_url}{path}", json=payload, headers=headers, timeout=self.timeout)
        except requests.RequestException as exc:
            raise ProductServiceError(str(exc)) from exc

    def reserve(self, product_id: int, quantity: int) -> dict[str, Any]:
        """Reserve stock. Returns {"product_id", "name", "price" (Decimal), ...}. Not retried (not idempotent)."""
        resp = self._post(f"/products/{product_id}/reserve", {"quantity": quantity})
        if resp.status_code == 404:
            raise ProductNotFound(product_id)
        if resp.status_code == 409:
            raise OutOfStock(product_id)
        if resp.status_code != 200:
            raise ProductServiceError(f"reserve returned {resp.status_code}")
        data = resp.json()
        data["price"] = Decimal(str(data["price"]))
        return data

    def release(self, product_id: int, quantity: int, attempts: int = 3) -> None:
        """Return stock. Retried on transport/5xx errors."""
        for attempt in range(1, attempts + 1):
            try:
                resp = self._post(f"/products/{product_id}/release", {"quantity": quantity})
                if resp.status_code == 200:
                    return
                if resp.status_code == 404:
                    logger.warning("release for unknown product ignored", extra={"product_id": product_id})
                    return
                raise ProductServiceError(f"release returned {resp.status_code}")
            except ProductServiceError as exc:
                if attempt == attempts:
                    raise
                logger.warning("release failed, retrying", extra={"product_id": product_id, "error": str(exc)})
                time.sleep(0.5 * attempt)
