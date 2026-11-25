"""Read-through cache for single products. Redis failures degrade to a cache miss, never an error."""

from __future__ import annotations

import logging

from app.business_metrics import PRODUCT_CACHE

logger = logging.getLogger(__name__)


def product_key(product_id: int) -> str:
    return f"product:{product_id}"


class ProductCache:
    def __init__(self, client, ttl_seconds: int) -> None:
        self.client = client
        self.ttl = ttl_seconds

    def get(self, product_id: int) -> str | None:
        try:
            value = self.client.get(product_key(product_id))
        except Exception as exc:  # noqa: BLE001
            PRODUCT_CACHE.labels("error").inc()
            logger.warning("cache get failed", extra={"product_id": product_id, "error": repr(exc)})
            return None
        PRODUCT_CACHE.labels("hit" if value is not None else "miss").inc()
        if isinstance(value, bytes):
            value = value.decode()
        return value

    def set(self, product_id: int, payload: str) -> None:
        try:
            self.client.set(product_key(product_id), payload, ex=self.ttl)
        except Exception as exc:  # noqa: BLE001
            logger.warning("cache set failed", extra={"product_id": product_id, "error": repr(exc)})

    def invalidate(self, product_id: int) -> None:
        try:
            self.client.delete(product_key(product_id))
        except Exception as exc:  # noqa: BLE001
            logger.warning("cache invalidate failed", extra={"product_id": product_id, "error": repr(exc)})
