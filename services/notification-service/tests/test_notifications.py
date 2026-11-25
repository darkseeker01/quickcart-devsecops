import pytest

from app import services
from app.models import Notification
from tests.conftest import event, make_token


def test_render_templates_per_event_type():
    subject, body = services.render("order.created", {"order_id": 5, "total_amount": "10.00"})
    assert subject == "Order #5 received" and "10.00" in body
    assert services.render("payment.completed", {"order_id": 5})[0] == "Payment confirmed for order #5"
    subject, body = services.render("payment.failed", {"order_id": 5, "reason": "declined"})
    assert "failed" in subject and "declined" in body


def test_handle_event_stores_notification(db):
    n = services.handle_event(db, event("e1", "order.created", total_amount="12.00"))
    assert n is not None
    assert n.recipient == "u1@example.com"
    assert n.status == "SENT"


def test_handle_event_is_idempotent(db):
    services.handle_event(db, event("e1", "payment.completed", amount="5.00"))
    assert services.handle_event(db, event("e1", "payment.completed", amount="5.00")) is None
    assert db.query(Notification).count() == 1


def test_invalid_event_raises_so_it_is_dead_lettered(db):
    with pytest.raises(ValueError):
        services.handle_event(db, {"event_type": "order.created", "data": {}})


def test_list_is_scoped_to_user_and_newest_first(client, db):
    services.handle_event(db, event("e1", "order.created", user_id=1))
    services.handle_event(db, event("e2", "payment.completed", user_id=1))
    services.handle_event(db, event("e3", "order.created", user_id=2))
    r = client.get("/notifications", headers={"Authorization": f"Bearer {make_token(1)}"})
    assert r.status_code == 200
    assert [n["event_id"] for n in r.json()] == ["e2", "e1"]


def test_list_requires_auth(client):
    assert client.get("/notifications").status_code == 401


def test_ops_endpoints(client):
    assert client.get("/health").status_code == 200
    assert "notifications_sent_total" in client.get("/metrics").text
