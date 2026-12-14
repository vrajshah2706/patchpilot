COMPOSE = docker compose -f infra/docker/docker-compose.yaml --env-file .env

.PHONY: up down reset migrate run test lint fmt

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

reset:  # wipes the database volume
	$(COMPOSE) down -v

migrate:
	cd apps/backend && alembic upgrade head

run:
	cd apps/backend && uvicorn app.main:app --reload

test:
	cd apps/backend && pytest -v

lint:
	cd apps/backend && ruff check . && ruff format --check .

fmt:
	cd apps/backend && ruff check . --fix && ruff format .