import os

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["JWT_SECRET"] = "test-secret-that-is-at-least-32-bytes-long"
os.environ["INTERNAL_API_TOKEN"] = "test-internal-token"

from datetime import UTC, datetime, timedelta  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.cache import ProductCache  # noqa: E402
from app.common.db import Base  # noqa: E402
from app.dependencies import database, get_cache  # noqa: E402
from app.main import app  # noqa: E402


class FakeRedis:
    """Minimal in-memory stand-in for the redis client methods we use."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, ex=None):
        self.store[key] = value

    def delete(self, key):
        self.store.pop(key, None)


def make_token(user_id: int = 1, role: str = "customer") -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "email": f"u{user_id}@example.com", "role": role, "exp": now + timedelta(minutes=5)}
    return jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")


@pytest.fixture(autouse=True)
def _schema():
    Base.metadata.create_all(database.engine)
    yield
    Base.metadata.drop_all(database.engine)


@pytest.fixture
def fake_redis() -> FakeRedis:
    return FakeRedis()


@pytest.fixture
def client(fake_redis):
    app.dependency_overrides[get_cache] = lambda: ProductCache(fake_redis, 60)
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def admin_headers():
    return {"Authorization": f"Bearer {make_token(99, 'admin')}"}


@pytest.fixture
def db():
    with database.SessionLocal() as session:
        yield session
