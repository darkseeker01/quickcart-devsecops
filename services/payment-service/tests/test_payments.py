from decimal import Decimal

from app import services
from app.models import Payment, PaymentStatus
from tests.conftest import make_token, order_created


def test_simulate_charge_respects_failure_rate():
    assert services.simulate_charge(0.0, rng=lambda: 0.0) is True
    assert services.simulate_charge(1.0, rng=lambda: 0.999) is False
    assert services.simulate_charge(0.1, rng=lambda: 0.05) is False
    assert services.simulate_charge(0.1, rng=lambda: 0.5) is True


def test_successful_payment_is_stored_and_published(db, publisher):
    payment = services.process_order_created(db, order_created(), publisher, 0.1, rng=lambda: 0.9)
    assert payment.status == PaymentStatus.COMPLETED
    assert payment.amount == Decimal("42.50")
    event_type, data = publisher.events[0]
    assert event_type == "payment.completed"
    assert data["order_id"] == 1 and data["amount"] == "42.50"


def test_failed_payment_publishes_failure_with_reason(db, publisher):
    payment = services.process_order_created(db, order_created(), publisher, 0.1, rng=lambda: 0.01)
    assert payment.status == PaymentStatus.FAILED
    event_type, data = publisher.events[0]
    assert event_type == "payment.failed"
    assert "reason" in data


def test_redelivery_does_not_charge_twice_but_republishes_outcome(db, publisher):
    services.process_order_created(db, order_created(), publisher, 0.0, rng=lambda: 0.5)
    # Second delivery would "fail" if re-simulated; the stored outcome must win.
    services.process_order_created(db, order_created(), publisher, 1.0, rng=lambda: 0.5)
    assert db.query(Payment).count() == 1
    assert [e[0] for e in publisher.events] == ["payment.completed", "payment.completed"]


def test_get_payment_is_scoped_to_owner(client, db, publisher):
    services.process_order_created(db, order_created(order_id=7, user_id=1), publisher, 0.0)
    owner = {"Authorization": f"Bearer {make_token(1)}"}
    other = {"Authorization": f"Bearer {make_token(2)}"}
    admin = {"Authorization": f"Bearer {make_token(3, 'admin')}"}
    r = client.get("/payments/7", headers=owner)
    assert r.status_code == 200 and r.json()["status"] == "COMPLETED"
    assert client.get("/payments/7", headers=other).status_code == 404
    assert client.get("/payments/7", headers=admin).status_code == 200
    assert client.get("/payments/7").status_code == 401


def test_ops_endpoints(client):
    assert client.get("/health").status_code == 200
    assert "payments_processed_total" in client.get("/metrics").text
