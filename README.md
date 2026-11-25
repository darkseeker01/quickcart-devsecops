# QuickCart

QuickCart is a small e-commerce order-management system built as five Python microservices and a React frontend. The business logic is kept simple on purpose. The project exists so you can practise DevOps, DevSecOps and observability on something shaped like production: health and readiness probes, Prometheus metrics, JSON logs with correlation IDs, optional OpenTelemetry tracing, async messaging with a dead-letter queue, database-per-service, and migrations that run on startup.

```
frontend (React + nginx :3000)
   │  /api/<svc>/*  (reverse proxy)
   ▼
user-service :8001 ── product-service :8002 ◄── HTTP reserve/release ── order-service :8003
                          │ Redis cache                                   │  ▲
                          ▼                                  order.created │  │ payment.completed / payment.failed
                       Postgres (one DB per service)                      ▼  │
                                                  RabbitMQ  topic exchange quickcart.events
                                                              │            │
                                                  payment-service :8004   notification-service :8005
```

Read [docs/architecture.md](docs/architecture.md) for the design and [docs/api-contracts.md](docs/api-contracts.md) for every endpoint and event schema.

## Prerequisites

- Docker with Compose v2 (Docker Desktop on Windows or macOS)
- GNU `make`, for the shortcuts below. On Windows, use Git Bash or WSL, or run the underlying `docker compose` commands yourself.
- Optional, for working outside containers: Python 3.12 and Node 20+

## Run locally

```bash
# optional: real secrets. Without .env, compose uses dev-only defaults.
cp deploy/compose/.env.example deploy/compose/.env

make up        # == docker compose -f deploy/compose/docker-compose.yml up --build -d
make seed      # admin user + 20 products
make ps        # all services should be "running"/"healthy"
make logs SERVICE=order-service
make down      # stop; `make clean` also deletes volumes
```

Open http://localhost:3000, register an account, add products to the cart and check out. The order shows as **PENDING**, then changes to **PAID** or **CANCELLED** within a couple of seconds. About 10% of payments fail on purpose (`PAYMENT_FAILURE_RATE`).

### Ports

| Component            | Port  | Docs                          |
|----------------------|-------|-------------------------------|
| frontend (nginx)     | 3000  | http://localhost:3000         |
| user-service         | 8001  | http://localhost:8001/docs    |
| product-service      | 8002  | http://localhost:8002/docs    |
| order-service        | 8003  | http://localhost:8003/docs    |
| payment-service      | 8004  | http://localhost:8004/docs    |
| notification-service | 8005  | http://localhost:8005/docs    |
| RabbitMQ management  | 15672 | http://localhost:15672 (user/pass from `.env`; dev default `quickcart` / `dev-only-rabbit-password`) |

Postgres and Redis are not published to the host. To reach them, use `docker compose -f deploy/compose/docker-compose.yml exec postgres psql -U quickcart`.

Every backend service exposes:

- `GET /health`: liveness. Never touches dependencies.
- `GET /ready`: readiness. Checks the DB, plus Redis or RabbitMQ where the service uses them. Returns 503 if any check fails.
- `GET /metrics`: Prometheus metrics: `http_requests_total`, `http_request_duration_seconds`, `events_published_total`, `events_consumed_total`, plus business metrics such as `orders_created_total`.
- `GET /docs`: Swagger UI.

## End-to-end curl flow

```bash
U=http://localhost:8001; P=http://localhost:8002; O=http://localhost:8003

# 1. register
curl -s -X POST $U/auth/register -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"password123","full_name":"Alice"}'

# 2. login
TOKEN=$(curl -s -X POST $U/auth/login -H 'Content-Type: application/json' \
  -d '{"email":"alice@example.com","password":"password123"}' | sed -E 's/.*"access_token":"([^"]+)".*/\1/')
curl -s $U/users/me -H "Authorization: Bearer $TOKEN"

# 3. list products (run `make seed` first)
curl -s "$P/products?page=1&size=5"

# 4. create an order (send your own correlation id to follow it through the logs)
curl -s -X POST $O/orders -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -H 'X-Correlation-ID: demo-123' \
  -d '{"items":[{"product_id":1,"quantity":2},{"product_id":3,"quantity":1}]}'

# 5. check status: PENDING -> PAID or CANCELLED within ~1-2s
sleep 2
curl -s $O/orders/1 -H "Authorization: Bearer $TOKEN"
curl -s http://localhost:8004/payments/1 -H "Authorization: Bearer $TOKEN"
curl -s http://localhost:8005/notifications -H "Authorization: Bearer $TOKEN"

# follow one request across all services
docker compose -f deploy/compose/docker-compose.yml logs | grep demo-123
```

To log in as admin (for product writes), use `ADMIN_EMAIL` / `ADMIN_PASSWORD`. The dev defaults are `admin@quickcart.local` / `dev-only-admin-password`.

## Tests and linting

```bash
make test        # pytest for all 5 services, each in a throwaway python:3.12-slim container
make lint        # ruff + black --check (backends), eslint (frontend), in containers
make test-local  # same tests with your local Python 3.12
```

The tests use in-memory SQLite and fakes for Redis, RabbitMQ and product-service, so they need no running infrastructure. To run a single service by hand:

```bash
cd services/order-service
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
pytest
```

## Configuration

All configuration comes from environment variables, read with `pydantic-settings`. Each service lists its variables in `services/<svc>/.env.example`, and the compose-level variables are in `deploy/compose/.env.example`. Secrets have no defaults in the application code. The compose file supplies **dev-only** fallbacks so that `docker compose up` works with zero setup. Override them with `deploy/compose/.env`.

To enable tracing, set `OTEL_ENABLED=true` and point `OTEL_EXPORTER_OTLP_ENDPOINT` at an OTLP/HTTP collector (port 4318). The compose stack does not include a collector. Adding one is left as an exercise.

## Repository layout

```
services/<name>/      app/ (code; app/common = cross-cutting modules, copied per service),
                      tests/, alembic/, Dockerfile, entrypoint.sh, requirements*.txt, .env.example
frontend/             React 18 + TS + Vite; Dockerfile builds with node and serves with nginx
deploy/compose/       docker-compose.yml, .env.example, postgres-init/
docs/                 architecture.md, api-contracts.md
```

## Intentionally left for you (practice ideas)

- Harden the Dockerfiles: multi-stage builds, a non-root user, `HEALTHCHECK`, smaller images, and pinned digests.
- Add CI: lint, test, build, image scan (Trivy/Grype), SAST (Bandit/Semgrep), secret scanning (gitleaks), SBOM.
- Add Prometheus, Grafana, Loki and an OTel collector or Jaeger to the compose stack; write alerts on `/ready`, error rate, and DLQ depth.
- Deploy to Kubernetes (manifests or Helm) with probes mapped to `/health` and `/ready`.
- Move secrets to a secrets manager, and replace the shared HS256 secret with RS256 and JWKS.
- Add a transactional outbox to order-service and payment-service. Today an event can be lost if the broker fails between the DB commit and the publish; see the architecture doc.
