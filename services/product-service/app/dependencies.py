"""Process-wide singletons and FastAPI dependencies (overridable in tests)."""

import hmac
from collections.abc import Iterator

import redis
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.cache import ProductCache
from app.common.db import Database
from app.common.security import CurrentUser, decode_token, make_current_user_dependency
from app.config import get_settings

settings = get_settings()
database = Database(settings.database_url)
redis_client = redis.Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
product_cache = ProductCache(redis_client, settings.product_cache_ttl_seconds)

_bearer = HTTPBearer(auto_error=False)


def get_db() -> Iterator[Session]:
    yield from database.get_session()


def get_cache() -> ProductCache:
    return product_cache


current_user = make_current_user_dependency(lambda: settings.jwt_secret)


def require_admin(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    if not user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user


def require_internal_or_admin(
    x_internal_token: str | None = Header(default=None),
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    """Stock endpoints are called by order-service (internal token) or by an admin."""
    if x_internal_token and hmac.compare_digest(x_internal_token, settings.internal_api_token):
        return "internal"
    if creds is not None:
        user = decode_token(creds.credentials, settings.jwt_secret)
        if user.is_admin:
            return f"admin:{user.id}"
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Internal token or admin role required")
