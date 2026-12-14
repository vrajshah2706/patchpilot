# PatchPilot

AI-powered GitHub pull request analysis. PatchPilot combines static analysis
(Semgrep), contextual code understanding and LLM reasoning to find potential
defects in a PR and explain them with evidence.

> **Status:** early development. See the checklist at the bottom.

## Tech stack

| Layer | Tools |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| Data | PostgreSQL, Redis, Celery |
| Frontend (planned) | Next.js, TypeScript, Tailwind CSS |
| DevOps | Docker Compose, GitHub Actions, pytest, ruff |

## Prerequisites

- Python 3.12+
- Docker with Docker Compose
- `make` (on Windows, use WSL)

## Quick start

```bash
cp .env.example .env          # then set POSTGRES_PASSWORD
python -m venv venv && source venv/bin/activate
pip install -r apps/backend/requirements-dev.txt

make up                       # start Postgres and Redis
make migrate                  # apply database migrations
make run                      # API at http://localhost:8000/docs
```

## Common commands

| Command | What it does |
|---|---|
| `make up` / `make down` | Start / stop Postgres and Redis |
| `make reset` | Stop and **delete** the database volume |
| `make migrate` | Apply Alembic migrations |
| `make run` | Run the backend with auto-reload |
| `make test` | Run the test suite (uses a separate `patchpilot_test` database) |
| `make lint` / `make fmt` | Check / auto-fix code style with ruff |

Check container status: `docker compose -f infra/docker/compose.yaml --env-file .env ps`

### Creating a migration

```bash
cd apps/backend
alembic revision --autogenerate -m "describe the change"
```

Always read the generated file before applying it with `make migrate`.

## Project layout

```
apps/
  backend/            FastAPI backend
    app/
      models/     SQLAlchemy models and status transitions
      schemas/    Pydantic request/response models
      tests/
    alembic/      Database migrations
  frontend/            Frontend (planned)
infra/docker/     Docker Compose
benchmark/        Evaluation harness (planned)
docs/             Architecture and API docs
```

## Design notes

- **UUID primary keys** and timezone-aware timestamps everywhere.
- **Enums stored as strings with CHECK constraints**, not native Postgres enums,
  so they are easy to change in migrations.
- **Review status transitions are explicit** and validated (`models/transitions.py`).
- **Idempotent analysis jobs** via a unique key derived from the event.
- Tests run against a real Postgres database, with each test rolled back.

## Roadmap

- [x] Project setup, Docker, config
- [x] Database schema and migrations
- [x] Health endpoint, model and transition tests, CI
- [ ] GitHub App auth and repository connection
- [ ] PR analysis pipeline (diff parser, Semgrep, context builder, LLM, validator)
- [ ] Background jobs (Celery) and webhooks
- [ ] Benchmark: static vs LLM vs hybrid
- [ ] Dashboard, deployment, demo