from typing import Any

from app import services
from app.common.messaging import Consumer
from app.dependencies import database, product_client, settings

QUEUE = "order-service.payment-events"
ROUTING_KEYS = ["payment.completed", "payment.failed"]


def on_payment_event(event: dict[str, Any]) -> None:
    with database.SessionLocal() as db:
        services.handle_payment_event(db, event, product_client)


def build_consumer() -> Consumer:
    return Consumer(settings.rabbitmq_url, QUEUE, ROUTING_KEYS, on_payment_event)
