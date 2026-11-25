from typing import Any

from app import services
from app.common.messaging import Consumer
from app.dependencies import database, publisher, settings

QUEUE = "payment-service.order-created"
ROUTING_KEYS = ["order.created"]


def on_order_created(event: dict[str, Any]) -> None:
    with database.SessionLocal() as db:
        services.process_order_created(db, event, publisher, settings.payment_failure_rate)


def build_consumer() -> Consumer:
    return Consumer(settings.rabbitmq_url, QUEUE, ROUTING_KEYS, on_order_created)
