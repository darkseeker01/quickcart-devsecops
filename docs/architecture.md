# QuickCart architecture

## Services

| Service              | Port | Owns (database)      | Sync dependencies             | Publishes                              | Consumes                               |
|----------------------|------|----------------------|-------------------------------|----------------------------------------|----------------------------------------|
| user-service         | 8001 | `users_db`           | Postgres                      | none                                   | none                                   |
| product-service      | 8002 | `products_db`        | Postgres, Redis               | none                                   | none                                   |
| order-service        | 8003 | `orders_db`          | Postgres, RabbitMQ, product-service (HTTP) | `order.created`           | `payment.completed`, `payment.failed`  |
| payment-service      | 8004 | `payments_db`        | Postgres, RabbitMQ            | `payment.completed`, `payment.failed`  | `order.created`                        |
| notification-service | 8005 | `notifications_db`   | Postgres, RabbitMQ            | none                                   | `order.*`, `payment.*`                 |

All five databases share one Postgres 16 server, but each service owns and migrates only its own database.

## Order flow (saga)

```
client ──POST /orders──► order-service
                           │ 1. for each item: POST product-service /products/{id}/reserve (X-Internal-Token)
                           │    any failure ⇒ release already-reserved items, return 404/409/503
                           │ 2. INSERT order (PENDING) + items, COMMIT
                           │ 3. publish order.created  (failure ⇒ mark CANCELLED, release stock, 503)
                           ▼
                     RabbitMQ quickcart.events
                           │
              ┌────────────┴─────────────┐
              ▼                          ▼
      payment-service             notification-service ("Order received" email)
       - payment row exists? re-publish stored outcome (idempotent)
       - else simulate charge (PAYMENT_FAILURE_RATE), INSERT payment, publish
         payment.completed | payment.failed
              │
              ▼
      order-service consumer
       - order not PENDING? ignore (idempotent)
       - completed ⇒ PAID
       - failed    ⇒ CANCELLED, then release stock for each item
```

## Messaging

- **Exchange:** `quickcart.events` (topic, durable). The routing key is the event type.
- **Queues** (durable, with dead-lettering to `quickcart.dlx`):
  - `payment-service.order-created`, bound to `order.created`
  - `order-service.payment-events`, bound to `payment.completed` and `payment.failed`
  - `notification-service.events`, bound to `order.*` and `payment.*`
- **Dead letters:** `quickcart.dlx` (fanout) routes to `quickcart.dead-letter`. If a handler raises, the consumer rejects the message without requeue, so poison messages end up here instead of looping. DLQ depth is a good alert signal.
- **Delivery:** at-least-once. Messages are persistent, publishers use confirms, and consumers ack manually (`prefetch=10`).
- **Idempotency:**
  - payment-service: unique `payments.order_id`
  - notification-service: unique `notifications.event_id`
  - order-service: only `PENDING` orders change state, so stock is released at most once
- **Reconnect:** each consumer runs in a background thread and reconnects with exponential backoff (1s up to 30s). The publisher reconnects lazily and retries 3 times.

## Cross-cutting concerns (`app/common/`, copied into each service)

| Module          | Purpose |
|-----------------|---------|
| `correlation.py`| Holds the current `X-Correlation-ID` in a `ContextVar`, and builds the headers for outbound calls. |
| `middleware.py` | Pure-ASGI middleware. It accepts an incoming correlation ID or generates one, echoes it in the response header, records the Prometheus request counter and latency histogram (labelled by route template), and writes the access log. |
| `logging.py`    | Writes JSON logs to stdout. Every line includes `service`, `correlation_id`, any `extra=` fields, and `trace_id`/`span_id` when OTel is on. |
| `messaging.py`  | Publisher and consumer. The correlation ID travels in the `x-correlation-id` AMQP header and in the event body. |
| `metrics.py`    | Shared metrics and the `/metrics` endpoint. |
| `health.py`     | `/health` (liveness) and `/ready` (dependency checks, 503 on failure). |
| `telemetry.py`  | Optional OpenTelemetry instrumentation for FastAPI, SQLAlchemy, requests and pika, exported over OTLP/HTTP. Disabled unless `OTEL_ENABLED=true`. |
| `security.py`   | HS256 JWT verification. The `CurrentUser` dependency reads `sub`, `email` and `role`. |
| `db.py`         | SQLAlchemy 2 engine and session factory (with `pool_pre_ping`). |

The common modules are copied into each service instead of shared as a package. This keeps every service's Docker build context self-contained, so each service can be built, scanned and released on its own. The cost is duplicated code. In a real organisation this would become a versioned internal library.

## Authentication

- user-service issues HS256 JWTs signed with `JWT_SECRET`, which every service shares. The claims are `sub` (user ID), `email`, `role` (`customer` or `admin`), `iat` and `exp`.
- product-service writes require `role=admin`.
- `/products/{id}/reserve` and `/release` require either the `X-Internal-Token` header (`INTERNAL_API_TOKEN`, compared in constant time) or an admin JWT.
- Users can read only their own orders, payments and notifications. Admins can read any order or payment.

## Caching

product-service caches `GET /products/{id}` in Redis under the key `product:{id}`, with a TTL of `PRODUCT_CACHE_TTL_SECONDS`. Update, delete, reserve and release all invalidate the key. If Redis fails, the request is treated as a cache miss and served from the database, and `product_cache_requests_total{result="error"}` is incremented. The response header `X-Cache: HIT|MISS` shows which path served the request.

## Known limitations (deliberate; good exercises)

1. **No transactional outbox.** order-service commits the order and then publishes the event. If the publish fails, the order is cancelled and its stock released. If the process crashes between the commit and the publish, the order stays `PENDING` forever. payment-service has the same gap between its commit and its publish. A redelivered `order.created` re-publishes the stored outcome, which covers most cases but not all.
2. **Reserve and release are not idempotent per order.** If a release fails after its retries, the compensation is only logged (`COMPENSATION FAILED` at ERROR level). The fix is to add an order reference to reservations.
3. **Migrations run on startup.** This is fine with one replica per service. With several replicas, run migrations as a separate job or init container.
4. **One shared HS256 secret.** Any service holding it can mint tokens. RS256 with a JWKS endpoint would fix this.
