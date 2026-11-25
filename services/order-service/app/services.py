"""Order business logic.

create_order is a small saga: reserve stock per item (compensating with releases on any failure),
persist the order as PENDING, then publish `order.created`. Payment results arrive asynchronously.
"""

from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.business_metrics import ORDER_CREATE_FAILURES, ORDER_STATUS_TRANSITIONS, ORDER_VALUE, ORDERS_CREATED
from app.common.security import CurrentUser
from app.models import Order, OrderItem, OrderStatus
from app.product_client import OutOfStock, ProductNotFound, ProductServiceError
from app.schemas import OrderItemIn

logger = logging.getLogger(__name__)


class StockClient(Protocol):
    def reserve(self, product_id: int, quantity: int) -> dict[str, Any]: ...
    def release(self, product_id: int, quantity: int) -> None: ...


class EventPublisher(Protocol):
    def publish(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]: ...


class OrderNotFound(Exception):
    pass


class OrderRejected(Exception):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail


def _release_all(client: StockClient, reserved: list[tuple[int, int]]) -> None:
    for product_id, quantity in reserved:
        try:
            client.release(product_id, quantity)
        except Exception:  # noqa: BLE001 - best effort compensation; logged for follow-up
            logger.exception(
                "COMPENSATION FAILED: stock not released", extra={"product_id": product_id, "quantity": quantity}
            )


def order_created_payload(order: Order) -> dict[str, Any]:
    return {
        "order_id": order.id,
        "user_id": order.user_id,
        "user_email": order.user_email,
        "total_amount": str(order.total_amount),
        "currency": "USD",
        "items": [
            {"product_id": i.product_id, "quantity": i.quantity, "unit_price": str(i.unit_price)} for i in order.items
        ],
    }


def create_order(
    db: Session, user: CurrentUser, items: list[OrderItemIn], client: StockClient, publisher: EventPublisher
) -> Order:
    reserved: list[tuple[int, int]] = []
    lines: list[OrderItem] = []
    try:
        for item in items:
            info = client.reserve(item.product_id, item.quantity)
            reserved.append((item.product_id, item.quantity))
            lines.append(
                OrderItem(
                    product_id=item.product_id,
                    product_name=info["name"],
                    unit_price=Decimal(str(info["price"])),
                    quantity=item.quantity,
                )
            )
    except ProductNotFound as exc:
        _release_all(client, reserved)
        ORDER_CREATE_FAILURES.labels("product_not_found").inc()
        raise OrderRejected("product_not_found", f"Product {exc.args[0]} not found") from exc
    except OutOfStock as exc:
        _release_all(client, reserved)
        ORDER_CREATE_FAILURES.labels("out_of_stock").inc()
        raise OrderRejected("out_of_stock", f"Insufficient stock for product {exc.args[0]}") from exc
    except ProductServiceError as exc:
        _release_all(client, reserved)
        ORDER_CREATE_FAILURES.labels("product_service_unavailable").inc()
        raise OrderRejected("upstream_unavailable", "Product service unavailable") from exc

    total = sum((line.unit_price * line.quantity for line in lines), Decimal("0"))
    order = Order(user_id=user.id, user_email=user.email, status=OrderStatus.PENDING, total_amount=total, items=lines)
    try:
        db.add(order)
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        _release_all(client, reserved)
        ORDER_CREATE_FAILURES.labels("database_error").inc()
        raise

    try:
        publisher.publish("order.created", order_created_payload(order))
    except Exception as exc:  # noqa: BLE001
        # Without the event the order would stay PENDING forever: cancel it and give the stock back.
        order.status = OrderStatus.CANCELLED
        db.commit()
        _release_all(client, reserved)
        ORDER_CREATE_FAILURES.labels("event_publish_failed").inc()
        raise OrderRejected("upstream_unavailable", "Could not publish order event") from exc

    ORDERS_CREATED.inc()
    ORDER_VALUE.observe(float(total))
    logger.info("order created", extra={"order_id": order.id, "user_id": user.id, "total_amount": str(total)})
    return order


def list_orders(db: Session, user_id: int) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.user_id == user_id).order_by(Order.id.desc())).all())


def get_order(db: Session, user: CurrentUser, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and not user.is_admin):
        raise OrderNotFound(order_id)  # do not leak existence of other users' orders
    return order


def handle_payment_event(db: Session, event: dict[str, Any], client: StockClient) -> None:
    """Idempotent: only a PENDING order transitions; duplicates/out-of-order deliveries are no-ops."""
    event_type = event.get("event_type")
    order_id = event.get("data", {}).get("order_id")
    order = db.get(Order, order_id) if order_id is not None else None
    if order is None:
        logger.warning("payment event for unknown order ignored", extra={"order_id": order_id})
        return
    if order.status != OrderStatus.PENDING:
        logger.info("duplicate payment event ignored", extra={"order_id": order.id, "status": order.status})
        return

    if event_type == "payment.completed":
        order.status = OrderStatus.PAID
        db.commit()
    elif event_type == "payment.failed":
        order.status = OrderStatus.CANCELLED
        db.commit()
        _release_all(client, [(i.product_id, i.quantity) for i in order.items])
    else:
        logger.warning("unexpected event type ignored", extra={"event_type": event_type})
        return
    ORDER_STATUS_TRANSITIONS.labels(order.status).inc()
    logger.info("order status updated", extra={"order_id": order.id, "status": order.status})
