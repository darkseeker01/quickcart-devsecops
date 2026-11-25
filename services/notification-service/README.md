# notification-service

Consumes `order.*` and `payment.*` events and records a mock email notification for each one (logged as "mock email sent"). Idempotent on `event_id`.

- Port: **8005**. Swagger UI: http://localhost:8005/docs
- Endpoints: `GET /notifications`
- Ops: `GET /health` (liveness), `GET /ready` (checks Postgres, RabbitMQ), `GET /metrics` (Prometheus)
- Configuration: see [.env.example](.env.example). Every variable is read with pydantic-settings.

## Run (outside Docker)

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                               # point it at local infrastructure
alembic upgrade head
uvicorn app.main:app --reload --port 8005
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
