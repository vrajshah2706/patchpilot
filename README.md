Tech Stack 
- Frontend - React, Typescript, Tailwind 
- Backend  - Python, FastAPI, PostGres, Redis, SQLAlchemy (ORM), Alembic (Database Migration)

- To start Docker 

1. go into infra/docker 
2. **Start**: docker compose --env-file ../../.env up -d
3. **Stop**:docker compose --env-file ../../.env down 
4. **Check status**: docker compose --env-file ../../.env ps


- To run backend
1. go into backend/app
2. **run** -  uvicorn app.main:app --reload

- to run test
**Note** pyproject.toml is mainly for test to ignore warnings 
1. go into apps/backend
2. **run** -  python -m pytest

- to create alembic database migration 
1. go into apps/backend
2. **run** - alembic revision --autogenerate -m "{name of migration}" 