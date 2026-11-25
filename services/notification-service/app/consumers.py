from typing import Any

from app import services
from app.common.messaging import Consumer
from app.dependencies import database, settings

QUEUE = "notification-service.events"
ROUTING_KEYS = ["order.*", "payment.*"]


def on_event(event: dict[str, Any]) -> None:
    with database.SessionLocal() as db:
        services.handle_event(db, event)


def build_consumer() -> Consumer:
    return Consumer(settings.rabbitmq_url, QUEUE, ROUTING_KEYS, on_event)
