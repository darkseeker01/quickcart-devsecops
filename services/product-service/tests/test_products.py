from decimal import Decimal

import pytest

from app import services
from app.schemas import ProductCreate
from tests.conftest import make_token

INTERNAL = {"X-Internal-Token": "test-internal-token"}


def _create(client, admin_headers, sku="SKU-1", stock=10, price=9.99):
    r = client.post(
        "/products", json={"sku": sku, "name": f"Item {sku}", "price": price, "stock": stock}, headers=admin_headers
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_reserve_is_atomic_and_rejects_oversell(db):
    p = services.create_product(db, ProductCreate(sku="A", name="A", price=Decimal("1.00"), stock=5))
    assert services.reserve_stock(db, p.id, 3).stock == 2
    with pytest.raises(services.InsufficientStock):
        services.reserve_stock(db, p.id, 3)
    assert services.get_product(db, p.id).stock == 2
    assert services.release_stock(db, p.id, 3).stock == 5


def test_reserve_unknown_product_raises_not_found(db):
    with pytest.raises(services.ProductNotFound):
        services.reserve_stock(db, 12345, 1)


def test_writes_require_admin(client, admin_headers):
    customer = {"Authorization": f"Bearer {make_token(1, 'customer')}"}
    body = {"sku": "X", "name": "X", "price": 1, "stock": 1}
    assert client.post("/products", json=body).status_code == 401
    assert client.post("/products", json=body, headers=customer).status_code == 403
    assert client.post("/products", json=body, headers=admin_headers).status_code == 201
    assert client.post("/products", json=body, headers=admin_headers).status_code == 409  # duplicate SKU


def test_pagination(client, admin_headers):
    for i in range(5):
        _create(client, admin_headers, sku=f"P{i}")
    r = client.get("/products", params={"page": 2, "size": 2})
    body = r.json()
    assert body["total"] == 5
    assert [p["sku"] for p in body["items"]] == ["P2", "P3"]


def test_get_product_is_cached_and_invalidated_on_write(client, admin_headers, fake_redis):
    p = _create(client, admin_headers)
    r1 = client.get(f"/products/{p['id']}")
    assert r1.headers["X-Cache"] == "MISS"
    r2 = client.get(f"/products/{p['id']}")
    assert r2.headers["X-Cache"] == "HIT"
    assert r2.json()["price"] == 9.99

    client.put(f"/products/{p['id']}", json={"price": 5.5}, headers=admin_headers)
    assert f"product:{p['id']}" not in fake_redis.store
    r3 = client.get(f"/products/{p['id']}")
    assert r3.headers["X-Cache"] == "MISS" and r3.json()["price"] == 5.5


def test_reserve_endpoint_requires_internal_token(client, admin_headers):
    p = _create(client, admin_headers, stock=2)
    customer = {"Authorization": f"Bearer {make_token(1)}"}
    assert client.post(f"/products/{p['id']}/reserve", json={"quantity": 1}, headers=customer).status_code == 403
    assert (
        client.post(
            f"/products/{p['id']}/reserve", json={"quantity": 1}, headers={"X-Internal-Token": "nope"}
        ).status_code
        == 403
    )
    r = client.post(f"/products/{p['id']}/reserve", json={"quantity": 2}, headers=INTERNAL)
    assert r.status_code == 200 and r.json()["remaining_stock"] == 0
    assert client.post(f"/products/{p['id']}/reserve", json={"quantity": 1}, headers=INTERNAL).status_code == 409
    r = client.post(f"/products/{p['id']}/release", json={"quantity": 2}, headers=INTERNAL)
    assert r.json()["remaining_stock"] == 2


def test_cache_failure_degrades_gracefully(client, admin_headers, fake_redis):
    p = _create(client, admin_headers)

    def boom(*args, **kwargs):
        raise ConnectionError("redis down")

    fake_redis.get = boom
    fake_redis.set = boom
    r = client.get(f"/products/{p['id']}")
    assert r.status_code == 200 and r.headers["X-Cache"] == "MISS"


def test_health_and_metrics(client):
    assert client.get("/health").json() == {"status": "ok"}
    metrics = client.get("/metrics").text
    assert "http_requests_total" in metrics and "products_created_total" in metrics
