"""JWT verification shared by every service (tokens are issued by user-service)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

JWT_ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    email: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def decode_token(token: str, secret: str) -> CurrentUser:
    try:
        claims = jwt.decode(token, secret, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]})
        return CurrentUser(id=int(claims["sub"]), email=claims.get("email", ""), role=claims.get("role", "customer"))
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise _unauthorized("Invalid or expired token") from exc


def make_current_user_dependency(get_secret: Callable[[], str]):
    """Build a FastAPI dependency that returns the authenticated user."""

    def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
        if creds is None or creds.scheme.lower() != "bearer":
            raise _unauthorized("Not authenticated")
        return decode_token(creds.credentials, get_secret())

    return current_user
