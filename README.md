- To start Docker 

1. go into infra/docker 
2. **Start**: docker compose --env-file ../../.env up -d
3. **Stop**:docker compose --env-file ../../.env down 
4. **Check status**: docker compose --env-file ../../.env ps


- To run backend
1. go into backend/app
2. **run** -  uvicorn app.main:app --reload