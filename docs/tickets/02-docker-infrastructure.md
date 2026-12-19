---
status: done
blocked-by: ["01"]
---

# 02: Docker Compose Infrastructure

**Blocked by:** 01 (Devcontainer + Project Scaffold)
**Status:** done (2026-12-19 — all acceptance criteria verified on host; results below)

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

- [x] `docker compose up -d` starts all services without errors
- [x] `docker compose ps` shows all services as healthy
- [x] Qdrant dashboard accessible at `http://localhost:6333/dashboard`
- [x] Reranker responds to `curl http://localhost:8001/health` with 200 OK
- [x] Langfuse UI accessible at `http://localhost:3000`
- [x] Data persists across `docker compose restart` (named volumes working)
- [x] All services can communicate on the shared Docker network

## Design decisions (resolved during implementation, 2026-12-19)

### 1. Devcontainer ↔ compose connectivity (the crux on this host)

The devcontainer shares the **host** Docker daemon via the socket mount, so
`docker compose up` creates *sibling* containers — the devcontainer is not on
the compose network. Published ports are bound to `127.0.0.1` (headless-host
rule), and host loopback is unreachable from inside another container, so
host-gateway/`extra_hosts` approaches cannot work.

**Chosen design:** all services share one compose network with the stable
explicit name `findoc-rag-net`; ports are published on `127.0.0.1` for
host/user access; and `scripts/connect-devcontainer.sh` (idempotent) attaches
the devcontainer to `findoc-rag-net` once, after which the app reaches
services by name (`qdrant:6333`, `reranker:8001`, `langfuse:3000`).
`.env.example` defaults to service names and documents the localhost
alternatives for host-run apps. Re-run the script after `docker compose down`
+ `up` (down removes the network) or a devcontainer rebuild.

### 2. Host is aarch64 — image tags chosen accordingly

This host is Oracle Ampere **aarch64** with no qemu/binfmt emulation
(`exec format error` for amd64 images), so every image must have a native
arm64 build:

- `qdrant/qdrant:v1.20.4` — multi-arch, verified arm64.
- `postgres:16.16-alpine` — multi-arch, verified arm64.
- `langfuse/langfuse:2.95` (= 2.95.11) — has a linux/arm64 manifest.
- Reranker: huggingface text-embeddings-inference (TEI). The multi-arch
  `cpu-1.10.1` tag is **amd64-only**; TEI publishes a dedicated
  `cpu-arm64-1.10.1` tag, used here via `RERANKER_IMAGE` (`.env.example`
  documents the x86_64 alternative). TEI serves `BAAI/bge-reranker-large`
  (configurable via `RERANKER_MODEL_ID`; `bge-reranker-base` is the
  small-host fallback) with `GET /health` and `POST /rerank`.

### 3. Langfuse v2 line + Python SDK v2 pin (user-approved 2026-12-19)

The ticket wording ("PostgreSQL backend") matches the Langfuse **v2**
architecture. Verified facts that drove the decision:

- The devcontainer had `langfuse` SDK **5.3.0**, which only supports server
  **v4** (≥ 4.59.0); server v2/v3 are unsupported by SDK v5.
- Self-hosted Langfuse v3/v4 needs 6 services (web, worker, Postgres,
  ClickHouse, Redis, MinIO) and ≥ 9 GB RAM — infeasible on this host
  (11 GB RAM / 2 CPUs, shared with the devcontainer and other projects).
- Langfuse **v2.95** (single container + Postgres, ~240 MB image, native
  arm64) fits easily and pairs with SDK **v2.x**.

**Decision (user-approved):** run `langfuse/langfuse:2.95` and pin the Python
SDK to `langfuse==2.60.10` (latest v2 release) in
`.devcontainer/devcontainer.json` `postCreateCommand`. Later tickets write
tracing code against the SDK v2 API. Verified end-to-end: a trace sent from
the devcontainer with SDK 2.60.10 is stored and retrievable via the API.

### 4. Health checks — quirks found empirically

- **Qdrant / TEI images** ship bash but no curl/wget → HTTP probe via
  `bash /dev/tcp` (verified against live containers).
- **Langfuse v2.95.11**: (a) health endpoint is `/api/public/health`
  (`/api/health` 404s on v2); (b) the entrypoint binds Next.js to the
  container's eth0 IP, not localhost → probe via `http://$(hostname -i):3000`;
  (c) image ships `wget` (no curl).
- **Postgres**: `pg_isready` (in-image).

### 5. Langfuse auto-provisioning (`LANGFUSE_INIT_*`)

The v2.95.11 seed (runs at every boot, idempotent upserts) is **gated on the
`LANGFUSE_INIT_ORG_ID` / `LANGFUSE_INIT_PROJECT_ID` variables** — setting only
the `*_NAME` variables does nothing (verified by reading the image's seed
code and testing). Compose therefore sets the full set: org/project IDs +
names, project public/secret keys, and the admin user
(email/name/password). Verified: `curl -u pk-lf-test:sk-lf-test
/api/public/projects` returns the provisioned project.

## Validation

```bash
docker compose up -d
sleep 10
docker compose ps
curl http://localhost:6333/healthz
curl http://localhost:8001/health
curl http://localhost:3000/api/public/health   # v2.95 endpoint; ticket originally said /api/health (404 on v2)
# Restart and verify data persistence
docker compose restart
sleep 5
curl http://localhost:6333/collections
```

### Recorded results (2026-12-19, on host)

- `docker compose up -d` → all 4 containers created/started, no errors.
- `docker compose ps` → `findoc-db`, `findoc-langfuse`, `findoc-qdrant`,
  `findoc-reranker` all `(healthy)`.
- `curl http://localhost:6333/healthz` → `healthz check passed` [200].
- `curl http://localhost:8001/health` → [200].
- `curl http://localhost:3000/api/public/health` →
  `{"status":"OK","version":"2.95.11"}` [200].
- `http://localhost:6333/dashboard` → [200]; `http://localhost:3000` → [200].
- **Persistence:** seeded collection `persistence_check` (1 point) →
  `docker compose restart` → all 4 healthy again within ~20 s (reranker model
  cache in named volume) → collection + point retrieved intact
  (`points_count: 1`, payload `{'note': 'persistence probe'}`); probe
  collection deleted afterwards.
- **Reranker functional:** `POST /rerank` with query "invoice total amount"
  ranked "invoice INV-001 total: $5000" at 0.968 vs ~0.00008 for irrelevant
  texts — model genuinely loaded, not just port-open.
- **Shared network:** langfuse→db (healthy depends_on); after
  `./scripts/connect-devcontainer.sh`, curl from inside the devcontainer:
  `qdrant:6333/healthz` 200, `reranker:8001/health` 200,
  `langfuse:3000/api/public/health` 200. Script verified idempotent.
- **Observability end-to-end:** trace sent from devcontainer via pinned SDK
  2.60.10 → visible via `GET /api/public/traces` with provisioned keys.
- First-start note: the reranker downloads `bge-reranker-large` (~2.2 GB ONNX)
  into the `reranker_cache` volume on first `up` (health check `start_period`
  is 900 s to accommodate this); subsequent starts are fast.

Covers spec behaviors: **B7** (Docker Compose one-command startup), **Constraints** (infrastructure)
