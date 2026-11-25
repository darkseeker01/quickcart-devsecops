# user-service

Registers users (bcrypt password hashes), logs them in and issues HS256 JWTs, and serves the caller's profile. `python -m app.seed` creates the admin user from `ADMIN_EMAIL`/`ADMIN_PASSWORD`.

- Port: **8001**. Swagger UI: http://localhost:8001/docs
- Endpoints: `POST /auth/register`, `POST /auth/login`, `GET /users/me`
- Ops: `GET /health` (liveness), `GET /ready` (checks Postgres), `GET /metrics` (Prometheus)
- Configuration: see [.env.example](.env.example). Every variable is read with pydantic-settings.

## Run (outside Docker)

```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env                               # point it at local infrastructure
alembic upgrade head
uvicorn app.main:app --reload --port 8001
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
