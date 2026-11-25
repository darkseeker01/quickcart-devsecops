import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["RABBITMQ_URL"] = "amqp://guest:guest@localhost:5672/%2F"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["CONSUMER_ENABLED"] = "false"

from datetime import UTC, datetime, timedelta  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.common.db import Base  # noqa: E402
from app.dependencies import database  # noqa: E402
from app.main import app  # noqa: E402


def make_token(user_id: int = 1, role: str = "customer") -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "email": f"u{user_id}@example.com", "role": role, "exp": now + timedelta(minutes=5)}
    return jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")


def event(event_id: str, event_type: str, user_id: int = 1, **data) -> dict:
    return {
        "event_id": event_id,
        "event_type": event_type,
        "data": {"order_id": 10, "user_id": user_id, "user_email": f"u{user_id}@example.com", **data},
    }


@pytest.fixture(autouse=True)
def _schema():
    Base.metadata.create_all(database.engine)
    yield
    Base.metadata.drop_all(database.engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def db():
    with database.SessionLocal() as session:
        yield session
