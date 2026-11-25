"""Process-wide singletons and FastAPI dependencies (overridable in tests)."""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.common.db import Database
from app.common.messaging import Publisher
from app.common.security import make_current_user_dependency
from app.config import get_settings
from app.product_client import ProductClient

settings = get_settings()
database = Database(settings.database_url)
publisher = Publisher(settings.rabbitmq_url)
product_client = ProductClient(settings.product_service_url, settings.internal_api_token, settings.http_timeout_seconds)


def get_db() -> Iterator[Session]:
    yield from database.get_session()


def get_publisher() -> Publisher:
    return publisher


def get_product_client() -> ProductClient:
    return product_client


current_user = make_current_user_dependency(lambda: settings.jwt_secret)
