"""Payment simulation. Idempotent: one payment row per order (unique constraint).

On redelivery of an `order.created` event we re-publish the stored outcome instead of charging
again. This covers the case where the payment was saved but the outcome event was never published.
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business_metrics import PAYMENT_AMOUNT, PAYMENTS_PROCESSED
from app.models import Payment, PaymentStatus

logger = logging.getLogger(__name__)


class EventPublisher(Protocol):
    def publish(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]: ...


def get_payment_by_order(db: Session, order_id: int) -> Payment | None:
    return db.scalar(select(Payment).where(Payment.order_id == order_id))


def outcome_event(payment: Payment) -> tuple[str, dict[str, Any]]:
    event_type = "payment.completed" if payment.status == PaymentStatus.COMPLETED else "payment.failed"
    data: dict[str, Any] = {
        "payment_id": payment.id,
        "order_id": payment.order_id,
        "user_id": payment.user_id,
        "user_email": payment.user_email,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "status": payment.status,
    }
    if payment.failure_reason:
        data["reason"] = payment.failure_reason
    return event_type, data


def simulate_charge(failure_rate: float, rng: Callable[[], float] = random.random) -> bool:
    """Return True if the (fake) charge succeeds."""
    return rng() >= failure_rate


def process_order_created(
    db: Session,
    event: dict[str, Any],
    publisher: EventPublisher,
    failure_rate: float,
    rng: Callable[[], float] = random.random,
) -> Payment:
    data = event["data"]
    order_id = int(data["order_id"])

    existing = get_payment_by_order(db, order_id)
    if existing is not None:
        logger.info("duplicate order.created; re-publishing stored outcome", extra={"order_id": order_id})
        publisher.publish(*outcome_event(existing))
        return existing

    success = simulate_charge(failure_rate, rng)
    payment = Payment(
        order_id=order_id,
        user_id=int(data["user_id"]),
        user_email=data.get("user_email", ""),
        amount=Decimal(str(data["total_amount"])),
        currency=data.get("currency", "USD"),
        status=PaymentStatus.COMPLETED if success else PaymentStatus.FAILED,
        failure_reason=None if success else "Card declined (simulated)",
    )
    db.add(payment)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent consumer stored it first; fall back to that row.
        db.rollback()
        payment = get_payment_by_order(db, order_id)
        if payment is None:
            raise
    db.refresh(payment)

    PAYMENTS_PROCESSED.labels(payment.status).inc()
    PAYMENT_AMOUNT.labels(payment.status).observe(float(payment.amount))
    logger.info("payment processed", extra={"order_id": order_id, "status": payment.status})
    publisher.publish(*outcome_event(payment))
    return payment
