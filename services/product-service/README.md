# product-service

Product catalogue. Admins can create, update and delete products. Paginated listing; `GET /products/{id}` is cached in Redis (TTL) and invalidated on every write. Stock reserve and release are atomic conditional UPDATEs, called by order-service with `X-Internal-Token`. `python -m app.seed` inserts 20 demo products.

- Port: **8002**. Swagger UI: http://localhost:8002/docs
- Endpoints: `GET /products`, `GET|PUT|DELETE /products/{id}`, `POST /products`, `POST /products/{id}/reserve`, `POST /products/{id}/release`
- Ops: `GET /health` (liveness), `GET /ready` (checks Postgres, Redis), `GET /metrics` (Prometheus)
- Configuration: see [.env.example](.env.example). Every variable is read with pydantic-settings.

## Run (outside Docker)

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                               # point it at local infrastructure
alembic upgrade head
uvicorn app.main:app --reload --port 8002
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
