# QuickCart API contracts

Each service also serves an interactive OpenAPI spec at `/docs` and `/openapi.json`.

**Conventions**

- JSON in and out.
- Errors use FastAPI's shape: `{"detail": "..."}`, or a list of validation errors with status 422.
- Authenticated endpoints need `Authorization: Bearer <JWT>`.
- `X-Correlation-ID` is optional on requests. It is always echoed on responses, and generated when absent.
- Money is stored as `NUMERIC`. It is serialised as a JSON number in REST responses and as a decimal **string** in events.

## Ops endpoints (every service)

| Method | Path       | Auth | Response |
|--------|------------|------|----------|
| GET    | `/health`  | none | `200 {"status":"ok"}` |
| GET    | `/ready`   | none | `200 {"status":"ready","checks":{"database":"ok",...}}`, or `503` with `"not_ready"` and the failing check |
| GET    | `/metrics` | none | Prometheus text format |
| GET    | `/docs`    | none | Swagger UI |

## user-service (8001)

| Method | Path             | Auth   | Body | Success | Errors |
|--------|------------------|--------|------|---------|--------|
| POST   | `/auth/register` | none   | `{"email","password"(8-72 chars),"full_name"?}` | `201` User | `409` email taken, `422` |
| POST   | `/auth/login`    | none   | `{"email","password"}` | `200 {"access_token","token_type":"bearer","expires_in"}` | `401` |
| GET    | `/users/me`      | JWT    | none | `200` User | `401`, `404` |

User: `{"id":1,"email":"alice@example.com","full_name":"Alice","role":"customer","created_at":"..."}`

JWT claims: `{"sub":"1","email":"alice@example.com","role":"customer","iat":...,"exp":...}`, signed HS256 with `JWT_SECRET`.

## product-service (8002)

| Method | Path                         | Auth                         | Body | Success | Errors |
|--------|------------------------------|------------------------------|------|---------|--------|
| GET    | `/products?page=1&size=20`   | none                         | none | `200 {"items":[Product],"total","page","size"}` (size 1-100) | `422` |
| GET    | `/products/{id}`             | none                         | none | `200` Product + header `X-Cache: HIT\|MISS` | `404` |
| POST   | `/products`                  | admin JWT                    | `{"sku","name","description"?,"price">0,"stock">=0}` | `201` Product | `401`, `403`, `409` duplicate SKU |
| PUT    | `/products/{id}`             | admin JWT                    | any subset of `name, description, price, stock` | `200` Product | `401`, `403`, `404` |
| DELETE | `/products/{id}`             | admin JWT                    | none | `204` | `401`, `403`, `404` |
| POST   | `/products/{id}/reserve`     | `X-Internal-Token` or admin JWT | `{"quantity":1-1000}` | `200` StockChange | `403`, `404`, `409` insufficient stock |
| POST   | `/products/{id}/release`     | `X-Internal-Token` or admin JWT | `{"quantity":1-1000}` | `200` StockChange | `403`, `404` |

Product: `{"id":1,"sku":"QC-001","name":"Wireless Mouse","description":"...","price":24.99,"stock":150,"created_at":"...","updated_at":"..."}`

StockChange: `{"product_id":1,"name":"Wireless Mouse","price":24.99,"quantity":2,"remaining_stock":148}`

Reserve is atomic: `UPDATE ... SET stock = stock - :q WHERE id = :id AND stock >= :q`.

## order-service (8003)

| Method | Path            | Auth | Body | Success | Errors |
|--------|-----------------|------|------|---------|--------|
| POST   | `/orders`       | JWT  | `{"items":[{"product_id","quantity"(1-100)}]}` (1-50 lines; duplicate products are merged) | `201` Order (`status: "PENDING"`) | `401`, `404` unknown product, `409` out of stock, `503` product-service/broker unavailable, `422` |
| GET    | `/orders`       | JWT  | none | `200 [Order]`: the caller's orders, newest first | `401` |
| GET    | `/orders/{id}`  | JWT  | none | `200` Order (own orders only; admins see all) | `401`, `404` |

Order:
```json
{"id":1,"user_id":1,"status":"PENDING|PAID|CANCELLED","total_amount":74.48,
 "items":[{"product_id":1,"product_name":"Wireless Mouse","unit_price":24.99,"quantity":2}],
 "created_at":"...","updated_at":"..."}
```

## payment-service (8004)

| Method | Path                   | Auth | Success | Errors |
|--------|------------------------|------|---------|--------|
| GET    | `/payments/{order_id}` | JWT (owner or admin) | `200` Payment | `401`, `404` |

Payment: `{"id":1,"order_id":1,"user_id":1,"amount":74.48,"currency":"USD","status":"COMPLETED|FAILED","failure_reason":null,"created_at":"..."}`

## notification-service (8005)

| Method | Path                       | Auth | Success |
|--------|----------------------------|------|---------|
| GET    | `/notifications?limit=50`  | JWT  | `200 [Notification]`: the caller's notifications, newest first (limit 1-200) |

Notification: `{"id":1,"event_id":"…","event_type":"order.created","recipient":"alice@example.com","channel":"email","subject":"Order #1 received","body":"…","status":"SENT","created_at":"..."}`

---

## RabbitMQ events

**Transport**

- Exchange `quickcart.events` (topic, durable). The routing key is `event_type`.
- Messages are persistent (`delivery_mode=2`) and use `content_type=application/json`.
- AMQP properties: `message_id` = `event_id`, and `type` = `event_type`.
- AMQP headers: `x-correlation-id` and `event_type`.

**Envelope** (all events):

```json
{
  "event_id": "5b0c6f0e-2d8a-4c3e-9a51-3f7f0d1c2b9a",
  "event_type": "order.created",
  "occurred_at": "2026-11-23T10:15:30.123456+00:00",
  "correlation_id": "demo-123",
  "data": { }
}
```

### `order.created` (order-service → payment-service, notification-service)

```json
"data": {
  "order_id": 1,
  "user_id": 1,
  "user_email": "alice@example.com",
  "total_amount": "74.48",
  "currency": "USD",
  "items": [
    {"product_id": 1, "quantity": 2, "unit_price": "24.99"},
    {"product_id": 3, "quantity": 1, "unit_price": "24.50"}
  ]
}
```

### `payment.completed` (payment-service → order-service, notification-service)

```json
"data": {
  "payment_id": 1,
  "order_id": 1,
  "user_id": 1,
  "user_email": "alice@example.com",
  "amount": "74.48",
  "currency": "USD",
  "status": "COMPLETED"
}
```

### `payment.failed` (payment-service → order-service, notification-service)

Same as `payment.completed`, except `"status": "FAILED"` and an added `"reason": "Card declined (simulated)"`.

### Consumer guarantees

| Consumer             | Queue                             | Idempotency key |
|----------------------|-----------------------------------|-----------------|
| payment-service      | `payment-service.order-created`   | `data.order_id` (unique payment per order; a redelivery re-publishes the stored outcome) |
| order-service        | `order-service.payment-events`    | order status (only a `PENDING` order transitions) |
| notification-service | `notification-service.events`     | `event_id` (unique) |

If a handler raises, the message is rejected without requeue and goes to `quickcart.dlx`, then to the `quickcart.dead-letter` queue.
