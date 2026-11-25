# order-service

Creates orders: reserves stock in product-service (compensating with releases on failure), saves the order as PENDING and publishes `order.created`. Consumes `payment.completed` (sets PAID) and `payment.failed` (sets CANCELLED and releases stock). The consumer is idempotent.

- Port: **8003**. Swagger UI: http://localhost:8003/docs
- Endpoints: `POST /orders`, `GET /orders`, `GET /orders/{id}`
- Ops: `GET /health` (liveness), `GET /ready` (checks Postgres, RabbitMQ), `GET /metrics` (Prometheus)
- Configuration: see [.env.example](.env.example). Every variable is read with pydantic-settings.

## Run (outside Docker)

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                               # point it at local infrastructure
alembic upgrade head
uvicorn app.main:app --reload --port 8003
```

In Docker, [entrypoint.sh](entrypoint.sh) runs `alembic upgrade head` (retrying up to 10 times) and then starts uvicorn.

## Test and lint

```bash
pytest                       # in-memory SQLite and fakes; no infrastructure needed
ruff check . && black --check .
```

## Layout

- `app/api.py`: routes. `app/services.py`: business logic. `app/models.py`, `app/schemas.py`
- `app/dependencies.py`: singletons and FastAPI dependencies (overridden in tests)
- `app/business_metrics.py`: service-specific Prometheus metrics
- `app/common/`: cross-cutting modules (logging, correlation ID, metrics, messaging, telemetry), identical in every service
- `alembic/versions/`: migrations
