"""RabbitMQ publisher/consumer with reconnect logic, correlation-id headers and a DLQ.

Topology:
  - topic exchange  `quickcart.events`  (routing key == event type, e.g. `order.created`)
  - fanout exchange `quickcart.dlx`     -> queue `quickcart.dead-letter`
Each consumer declares its own durable queue that dead-letters to `quickcart.dlx`.
"""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pika
from pika.exceptions import AMQPError

from app.common.correlation import (
    get_correlation_id,
    new_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)
from app.common.metrics import EVENTS_CONSUMED, EVENTS_PUBLISHED

logger = logging.getLogger(__name__)

EXCHANGE = "quickcart.events"
DLX = "quickcart.dlx"
DLQ = "quickcart.dead-letter"


def _params(url: str) -> pika.URLParameters:
    params = pika.URLParameters(url)
    params.heartbeat = 30
    params.blocked_connection_timeout = 30
    params.connection_attempts = 1
    params.socket_timeout = 5
    return params


def _declare_topology(channel) -> None:
    channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
    channel.exchange_declare(exchange=DLX, exchange_type="fanout", durable=True)
    channel.queue_declare(queue=DLQ, durable=True)
    channel.queue_bind(queue=DLQ, exchange=DLX)


def build_event(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "occurred_at": datetime.now(UTC).isoformat(),
        "correlation_id": get_correlation_id(),
        "data": data,
    }


def check_rabbitmq(url: str) -> None:
    """Readiness probe: open and close a connection."""
    conn = pika.BlockingConnection(_params(url))
    conn.close()


class Publisher:
    """Publisher guarded by a lock (pika connections are not thread-safe); reconnects on failure."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._lock = threading.Lock()
        self._conn: pika.BlockingConnection | None = None
        self._channel = None

    def _ensure_channel(self):
        if self._conn is None or self._conn.is_closed or self._channel is None or self._channel.is_closed:
            self._conn = pika.BlockingConnection(_params(self.url))
            self._channel = self._conn.channel()
            self._channel.confirm_delivery()
            _declare_topology(self._channel)
        return self._channel

    def publish(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        event = build_event(event_type, data)
        body = json.dumps(event, default=str).encode()
        props = pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,  # persistent
            message_id=event["event_id"],
            type=event_type,
            headers={"x-correlation-id": event["correlation_id"] or "", "event_type": event_type},
        )
        with self._lock:
            for attempt in (1, 2, 3):
                try:
                    channel = self._ensure_channel()
                    channel.basic_publish(exchange=EXCHANGE, routing_key=event_type, body=body, properties=props)
                    EVENTS_PUBLISHED.labels(event_type, "success").inc()
                    logger.info("event published", extra={"event_type": event_type, "event_id": event["event_id"]})
                    return event
                except AMQPError as exc:
                    logger.warning(
                        "publish failed, reconnecting",
                        extra={"event_type": event_type, "attempt": attempt, "error": repr(exc)},
                    )
                    self._safe_close()
                    time.sleep(0.5 * attempt)
            EVENTS_PUBLISHED.labels(event_type, "failure").inc()
            raise RuntimeError(f"Could not publish {event_type} after retries")

    def _safe_close(self) -> None:
        try:
            if self._conn is not None and self._conn.is_open:
                self._conn.close()
        except Exception:  # noqa: BLE001
            pass
        self._conn = None
        self._channel = None

    def close(self) -> None:
        with self._lock:
            self._safe_close()


Handler = Callable[[dict[str, Any]], None]


class Consumer:
    """Background-thread consumer with exponential-backoff reconnect.

    Delivery is at-least-once, so handlers MUST be idempotent. A handler exception
    rejects the message without requeue, so it lands in the dead-letter queue.
    """

    def __init__(self, url: str, queue: str, routing_keys: list[str], handler: Handler, prefetch: int = 10) -> None:
        self.url = url
        self.queue = queue
        self.routing_keys = routing_keys
        self.handler = handler
        self.prefetch = prefetch
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._conn: pika.BlockingConnection | None = None
        self._channel = None
        self.connected = False

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name=f"consumer-{self.queue}", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        conn, channel = self._conn, self._channel
        if conn is not None and conn.is_open and channel is not None:
            try:
                conn.add_callback_threadsafe(channel.stop_consuming)
            except Exception:  # noqa: BLE001
                pass
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                self._conn = pika.BlockingConnection(_params(self.url))
                self._channel = self._conn.channel()
                _declare_topology(self._channel)
                self._channel.queue_declare(queue=self.queue, durable=True, arguments={"x-dead-letter-exchange": DLX})
                for key in self.routing_keys:
                    self._channel.queue_bind(queue=self.queue, exchange=EXCHANGE, routing_key=key)
                self._channel.basic_qos(prefetch_count=self.prefetch)
                self._channel.basic_consume(queue=self.queue, on_message_callback=self._on_message)
                self.connected = True
                backoff = 1.0
                logger.info("consumer connected", extra={"queue": self.queue, "routing_keys": self.routing_keys})
                self._channel.start_consuming()
            except AMQPError as exc:
                logger.warning(
                    "consumer connection lost, retrying",
                    extra={"queue": self.queue, "retry_in_s": backoff, "error": repr(exc)},
                )
            except Exception:  # noqa: BLE001
                logger.exception("consumer crashed, retrying", extra={"queue": self.queue})
            finally:
                self.connected = False
                try:
                    if self._conn is not None and self._conn.is_open:
                        self._conn.close()
                except Exception:  # noqa: BLE001
                    pass
            if self._stop.wait(backoff):
                break
            backoff = min(backoff * 2, 30.0)
        logger.info("consumer stopped", extra={"queue": self.queue})

    def _on_message(self, channel, method, properties, body: bytes) -> None:
        headers = (properties.headers or {}) if properties else {}
        try:
            event = json.loads(body)
        except json.JSONDecodeError:
            logger.error("malformed message rejected", extra={"queue": self.queue})
            EVENTS_CONSUMED.labels("unknown", "malformed").inc()
            channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
            return

        event_type = event.get("event_type", method.routing_key)
        cid = headers.get("x-correlation-id") or event.get("correlation_id") or new_correlation_id()
        token = set_correlation_id(cid)
        try:
            self.handler(event)
            channel.basic_ack(delivery_tag=method.delivery_tag)
            EVENTS_CONSUMED.labels(event_type, "success").inc()
            logger.info("event processed", extra={"event_type": event_type, "event_id": event.get("event_id")})
        except Exception:  # noqa: BLE001
            logger.exception(
                "event handler failed; dead-lettering",
                extra={"event_type": event_type, "event_id": event.get("event_id")},
            )
            EVENTS_CONSUMED.labels(event_type, "failure").inc()
            channel.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
        finally:
            reset_correlation_id(token)
