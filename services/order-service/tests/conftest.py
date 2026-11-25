import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["RABBITMQ_URL"] = "amqp://guest:guest@localhost:5672/%2F"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["INTERNAL_API_TOKEN"] = "test-internal-token"
os.environ["CONSUMER_ENABLED"] = "false"

from datetime import UTC, datetime, timedelta  # noqa: E402
from decimal import Decimal  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.common.db import Base  # noqa: E402
from app.dependencies import database, get_product_client, get_publisher  # noqa: E402
from app.main import app  # noqa: E402
from app.product_client import OutOfStock, ProductNotFound  # noqa: E402


class FakeProductClient:
    def __init__(self) -> None:
        self.stock = {1: 10, 2: 5}
        self.prices = {1: Decimal("10.00"), 2: Decimal("2.50")}

    def reserve(self, product_id, quantity):
        if product_id not in self.stock:
            raise ProductNotFound(product_id)
        if self.stock[product_id] < quantity:
            raise OutOfStock(product_id)
        self.stock[product_id] -= quantity
        return {"product_id": product_id, "name": f"Product {product_id}", "price": self.prices[product_id]}

    def release(self, product_id, quantity):
        self.stock[product_id] += quantity


class FakePublisher:
    def __init__(self, fail: bool = False) -> None:
        self.events: list[tuple[str, dict]] = []
        self.fail = fail

    def publish(self, event_type, data):
        if self.fail:
            raise RuntimeError("broker down")
        self.events.append((event_type, data))
        return {"event_type": event_type, "data": data}


def make_token(user_id: int = 1, role: str = "customer") -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "email": f"u{user_id}@example.com", "role": role, "exp": now + timedelta(minutes=5)}
    return jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")


def auth(user_id: int = 1) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_id)}"}


@pytest.fixture(autouse=True)
def _schema():
    Base.metadata.create_all(database.engine)
    yield
    Base.metadata.drop_all(database.engine)


@pytest.fixture
def products() -> FakeProductClient:
    return FakeProductClient()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def client(products, publisher):
    app.dependency_overrides[get_product_client] = lambda: products
    app.dependency_overrides[get_publisher] = lambda: publisher
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def db():
    with database.SessionLocal() as session:
        yield session
