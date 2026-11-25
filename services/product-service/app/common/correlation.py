"""Correlation-id context shared by HTTP middleware, outbound calls and message consumers."""

from __future__ import annotations

import uuid
from contextvars import ContextVar, Token

CORRELATION_HEADER = "X-Correlation-ID"
_correlation_id: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    return _correlation_id.get()


def set_correlation_id(value: str | None) -> Token:
    return _correlation_id.set(value)


def reset_correlation_id(token: Token) -> None:
    _correlation_id.reset(token)


def new_correlation_id() -> str:
    return str(uuid.uuid4())


def outbound_headers() -> dict[str, str]:
    """Headers for outbound HTTP calls so the correlation id flows downstream."""
    cid = get_correlation_id()
    return {CORRELATION_HEADER: cid} if cid else {}
