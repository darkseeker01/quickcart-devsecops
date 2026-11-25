# QuickCart developer commands. Requires Docker (with Compose v2) and GNU make.
# On Windows, run from Git Bash / WSL (MSYS path conversion is disabled below).

export MSYS_NO_PATHCONV := 1

COMPOSE      := docker compose -f deploy/compose/docker-compose.yml
SERVICES     := user-service product-service order-service payment-service notification-service
PYTHON_IMAGE := python:3.12-slim
NODE_IMAGE   := node:20-alpine
PIP_CACHE    := -v quickcart-pip-cache:/root/.cache/pip
SERVICE      ?=

.DEFAULT_GOAL := help
.PHONY: help up down clean ps logs seed smoke migrate test test-local lint lint-local fmt

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

up: ## Build and start the whole stack in the background
	$(COMPOSE) up --build -d
	@echo "Frontend: http://localhost:3000   RabbitMQ UI: http://localhost:15672"

down: ## Stop the stack (keeps volumes)
	$(COMPOSE) down

clean: ## Stop the stack and delete volumes (wipes all data)
	$(COMPOSE) down -v

ps: ## Show container status
	$(COMPOSE) ps

logs: ## Tail logs (all services, or SERVICE=order-service)
	$(COMPOSE) logs -f --tail=100 $(SERVICE)

seed: ## Create the admin user and ~20 products (idempotent)
	$(COMPOSE) exec -T user-service python -m app.seed
	$(COMPOSE) exec -T product-service python -m app.seed

smoke: ## End-to-end check against the running stack (health/ready/metrics + order flow)
	bash scripts/smoke-test.sh

migrate: ## Run Alembic migrations in every running service (also done on startup)
	@for s in $(SERVICES); do echo "== $$s"; $(COMPOSE) exec -T $$s alembic upgrade head || exit 1; done

test: ## Run every service's pytest suite in a throwaway python:3.12 container (no infra needed)
	@for s in $(SERVICES); do \
		echo "== $$s"; \
		docker run --rm $(PIP_CACHE) -e PYTHONDONTWRITEBYTECODE=1 -v "$(CURDIR)/services/$$s:/src" -w /src $(PYTHON_IMAGE) \
			sh -c "pip install -q --disable-pip-version-check --root-user-action=ignore -r requirements.txt -r requirements-dev.txt && pytest -p no:cacheprovider" \
			|| exit 1; \
	done

test-local: ## Run tests with your local Python 3.12 (deps must be installed)
	@for s in $(SERVICES); do echo "== $$s"; (cd services/$$s && python -m pytest -p no:cacheprovider) || exit 1; done

lint: ## ruff + black --check for backends, eslint for the frontend (all in containers)
	@for s in $(SERVICES); do \
		echo "== $$s"; \
		docker run --rm $(PIP_CACHE) -e PYTHONDONTWRITEBYTECODE=1 -v "$(CURDIR)/services/$$s:/src" -w /src $(PYTHON_IMAGE) \
			sh -c "pip install -q --disable-pip-version-check --root-user-action=ignore -r requirements-dev.txt && ruff check --no-cache . && black --check ." \
			|| exit 1; \
	done
	@echo "== frontend"
	docker run --rm -v "$(CURDIR)/frontend:/src" -v /src/node_modules -w /src $(NODE_IMAGE) sh -c "npm ci --no-audit --no-fund && npm run lint"

lint-local: ## Lint with local tools (ruff, black, npm)
	@for s in $(SERVICES); do (cd services/$$s && ruff check . && black --check .) || exit 1; done
	cd frontend && npm run lint

fmt: ## Auto-format backends with black + ruff --fix (local tools)
	@for s in $(SERVICES); do (cd services/$$s && ruff check --fix . && black .) || exit 1; done
