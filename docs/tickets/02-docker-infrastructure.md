---
status: ready
blocked-by: ["01"]
---

# 02: Docker Compose Infrastructure

**Blocked by:** 01 (Devcontainer + Project Scaffold)
**Status:** ready

## What to build

A `docker-compose.yml` that starts all supporting services (Qdrant, reranker, Langfuse) with one command. After this ticket, `docker compose up` brings up the full infrastructure stack.

## Scope

- `docker-compose.yml` with services:
  - **Qdrant** — vector database on port 6333
  - **bge-reranker** — cross-encoder reranking service on port 8001
  - **Langfuse** — observability on port 3000 (with PostgreSQL backend)
- Health checks for all services
- Named volumes for data persistence
- `.env.example` updated with service URLs
- Network configuration so services can communicate

**Leaves for later:** Application code that connects to these services, data ingestion, queries

## Acceptance criteria

- [ ] `docker compose up -d` starts all services without errors
- [ ] `docker compose ps` shows all services as healthy
- [ ] Qdrant dashboard accessible at `http://localhost:6333/dashboard`
- [ ] Reranker responds to `curl http://localhost:8001/health` with 200 OK
- [ ] Langfuse UI accessible at `http://localhost:3000`
- [ ] Data persists across `docker compose restart` (named volumes working)
- [ ] All services can communicate on the shared Docker network

## Validation

```bash
docker compose up -d
sleep 10
docker compose ps
curl http://localhost:6333/healthz
curl http://localhost:8001/health
curl http://localhost:3000/api/health
# Restart and verify data persistence
docker compose restart
sleep 5
curl http://localhost:6333/collections
```

Covers spec behaviors: **B7** (Docker Compose one-command startup), **Constraints** (infrastructure)
