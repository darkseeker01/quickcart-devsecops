"""Turn domain events into (mock) email notifications. Idempotent on event_id."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business_metrics import NOTIFICATIONS_DUPLICATE, NOTIFICATIONS_SENT
from app.models import Notification

logger = logging.getLogger(__name__)


def render(event_type: str, data: dict[str, Any]) -> tuple[str, str]:
    order_id = data.get("order_id")
    if event_type == "order.created":
        return (
            f"Order #{order_id} received",
            f"Thanks! We received your order #{order_id} totalling {data.get('total_amount')} "
            f"{data.get('currency', 'USD')}. We are processing your payment.",
        )
    if event_type == "payment.completed":
        return f"Payment confirmed for order #{order_id}", f"Your payment of {data.get('amount')} was successful."
    if event_type == "payment.failed":
        return (
            f"Payment failed for order #{order_id}",
            f"Your payment could not be processed ({data.get('reason', 'unknown reason')}). The order was cancelled.",
        )
    return f"Update: {event_type}", f"Event {event_type} for order #{order_id}."


def send_email(recipient: str, subject: str) -> None:
    """Mock delivery: a real implementation would call an email provider here."""
    logger.info("mock email sent", extra={"recipient": recipient, "subject": subject})


def handle_event(db: Session, event: dict[str, Any]) -> Notification | None:
    event_id = event.get("event_id")
    event_type = event.get("event_type", "unknown")
    data = event.get("data", {})
    if not event_id or data.get("user_id") is None:
        raise ValueError("event is missing event_id or data.user_id")

    if db.scalar(select(Notification).where(Notification.event_id == event_id)) is not None:
        NOTIFICATIONS_DUPLICATE.inc()
        logger.info("duplicate event skipped", extra={"event_id": event_id})
        return None

    subject, body = render(event_type, data)
    notification = Notification(
        event_id=event_id,
        event_type=event_type,
        user_id=int(data["user_id"]),
        recipient=data.get("user_email", ""),
        subject=subject,
        body=body,
    )
    db.add(notification)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # concurrent duplicate delivery won the race
        NOTIFICATIONS_DUPLICATE.inc()
        return None
    send_email(notification.recipient, subject)
    NOTIFICATIONS_SENT.labels(event_type).inc()
    return notification


def list_notifications(db: Session, user_id: int, limit: int) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == user_id).order_by(Notification.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())
