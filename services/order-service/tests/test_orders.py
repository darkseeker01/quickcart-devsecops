from app import services
from app.dependencies import get_publisher
from app.main import app
from app.models import Order, OrderStatus
from tests.conftest import FakePublisher, auth


def _order(client, items, user_id=1):
    return client.post("/orders", json={"items": items}, headers=auth(user_id))


def test_create_order_reserves_stock_and_publishes_event(client, products, publisher):
    r = _order(client, [{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 2}])
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["total_amount"] == 25.0
    assert products.stock == {1: 8, 2: 3}
    assert publisher.events[0][0] == "order.created"
    assert publisher.events[0][1]["order_id"] == body["id"]
    assert publisher.events[0][1]["total_amount"] == "25.00"


def test_duplicate_lines_are_merged(client, products):
    r = _order(client, [{"product_id": 1, "quantity": 1}, {"product_id": 1, "quantity": 2}])
    assert r.status_code == 201
    assert r.json()["items"][0]["quantity"] == 3
    assert products.stock[1] == 7


def test_out_of_stock_releases_earlier_reservations(client, products, publisher):
    r = _order(client, [{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 99}])
    assert r.status_code == 409
    assert products.stock == {1: 10, 2: 5}  # compensation released product 1
    assert publisher.events == []


def test_unknown_product_returns_404(client):
    assert _order(client, [{"product_id": 42, "quantity": 1}]).status_code == 404


def test_publish_failure_cancels_order_and_releases_stock(client, products, db):
    app.dependency_overrides[get_publisher] = lambda: FakePublisher(fail=True)
    r = _order(client, [{"product_id": 1, "quantity": 3}])
    assert r.status_code == 503
    assert products.stock[1] == 10
    assert db.query(Order).one().status == OrderStatus.CANCELLED


def test_users_only_see_their_own_orders(client):
    order_id = _order(client, [{"product_id": 1, "quantity": 1}], user_id=1).json()["id"]
    assert client.get(f"/orders/{order_id}", headers=auth(1)).status_code == 200
    assert client.get(f"/orders/{order_id}", headers=auth(2)).status_code == 404
    assert client.get("/orders", headers=auth(2)).json() == []
    assert len(client.get("/orders", headers=auth(1)).json()) == 1
    assert client.get("/orders").status_code == 401


def test_payment_completed_marks_paid_idempotently(client, products, db):
    order_id = _order(client, [{"product_id": 1, "quantity": 1}]).json()["id"]
    event = {"event_type": "payment.completed", "data": {"order_id": order_id}}
    services.handle_payment_event(db, event, products)
    services.handle_payment_event(db, event, products)  # redelivery is a no-op
    # A late, conflicting event must not flip a final state either.
    services.handle_payment_event(db, {"event_type": "payment.failed", "data": {"order_id": order_id}}, products)
    db.expire_all()
    assert db.get(Order, order_id).status == OrderStatus.PAID
    assert products.stock[1] == 9


def test_payment_failed_cancels_and_releases_stock_once(client, products, db):
    order_id = _order(client, [{"product_id": 2, "quantity": 4}]).json()["id"]
    assert products.stock[2] == 1
    event = {"event_type": "payment.failed", "data": {"order_id": order_id}}
    services.handle_payment_event(db, event, products)
    services.handle_payment_event(db, event, products)
    db.expire_all()
    assert db.get(Order, order_id).status == OrderStatus.CANCELLED
    assert products.stock[2] == 5  # released exactly once


def test_metrics_include_business_counter(client):
    _order(client, [{"product_id": 1, "quantity": 1}])
    assert "orders_created_total" in client.get("/metrics").text
