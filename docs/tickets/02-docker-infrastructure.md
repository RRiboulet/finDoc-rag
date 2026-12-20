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
alternatives for host-run apps. Re-run the script after a devcontainer
rebuild, or after `docker compose down` + `up` **if the network was actually
removed**. (Review 2026-12-20: the earlier "down removes the network" wording
was wrong while the devcontainer is attached — Docker refuses to remove a
network with active endpoints, so `down` errors but the network survives with
the devcontainer still attached, and after `up` no re-run is needed. For a
clean teardown, disconnect first — find the container name via its label
(`docker ps --filter label=devcontainer.local_folder=<repo path>`), then:
`docker network disconnect findoc-rag-net <devcontainer>`).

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
(email/name/password). The project keys are **required** (`:?` guards, no
defaults) — generate real ones per `.env.example`. Verified: project
retrievable via `/api/public/projects` with the provisioned keys.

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
  is 1800 s to accommodate this); subsequent starts are fast.

## Review remediations (2026-12-19, three independent reviewers: security / implementation / regression)

All three reviewers ran read-only probes against the live stack; every
empirical claim in this ticket reproduced. Findings and dispositions:

**Fixed in code (commit following this section):**
- `pyproject.toml` now enforces `langfuse>=2.0.0,<3` — previously the v2 pin
  existed only in `devcontainer.json`, so any fresh resolve/upgrade (CI, HF
  Spaces, `pip install -e . --upgrade`) would silently install SDK v5, which
  cannot talk to the v2 server.
- Langfuse project keys are now `:?`-required in compose (no defaults); the
  live `.env` keys were rotated from the repo-committed `pk-lf-test`/
  `sk-lf-test` defaults, which the live server accepted (proven 200 vs 401).
- `scripts/connect-devcontainer.sh` hardened: Docker-daemon pre-flight with
  an honest error (previously a socket permission error was misreported as
  "network does not exist"), symlink-safe repo-root resolution, fixed-string
  network match (`grep -qF`; the name was treated as a regex), multi-match
  label discovery now fails loudly instead of `head -1`, and auto-discovered
  containers are verified against the finDoc-rag image name.
- Langfuse image patch-pinned to `2.95.11` (was floating `2.95`); reranker
  first-start grace raised 900 s → 1800 s (≈35 min total, tolerates ~1 MB/s
  links); `.env` documented as `chmod 600` (was mode 644, readable by the
  second host user `opc`; live file fixed); README quick-start no longer
  presents unrunnable app commands as runnable; single-checkout assumption
  documented in compose header + README.
- `POSTGRES_PASSWORD` rotated (it was disclosed into a session transcript by
  a reviewer tooling bug): `ALTER USER` in the database + `.env` update +
  stack recreate; old default Langfuse API key row deleted from `api_keys`.

**Accepted / documented risks (not fixable in this repo):**
- **Local-user isolation:** 127.0.0.1 publishing blocks remote networks but
  NOT local host users — any local user can reach Qdrant/TEI/Langfuse via
  container bridge IPs (172.20.0.x), where Qdrant and TEI have no auth, and
  Postgres accepts TCP on its bridge IP despite having no published port.
  Inherent Docker bridge behavior; acceptable only while local users are
  trusted. Mitigations if that changes: Qdrant API key, TEI `--api-key`,
  iptables rules.
- **`ragas[tracing]` trap:** the ragas optional `tracing` extra requires
  `langfuse>=3.2.4`, which is incompatible with the v2 server. Later tickets
  needing RAGAS tracing (B5/B6) must use ragas WITHOUT the tracing extra, or
  revisit the Langfuse version decision (needs bigger hardware for v4).
- **Secrets visible in `docker inspect` / `compose config` stdout** —
  inherent to env-based config; docker access already equals host root.
- **Latent (pre-existing, ticket 01):** `remoteEnv.MISTRAL_API_KEY` resolves
  to `""` when the host env lacks the key, and python-dotenv
  (`override=False`) will not replace an existing-empty var.

**Host-owner decisions (made 2026-12-19, recorded so they are not relitigated
every session):**
- **Docker group membership — accepted + documented.** Host `ubuntu` is a
  member of gid 988 (docker), i.e. root-equivalent on the host (any process
  running as ubuntu can `docker run -v /:/h --rm alpine chroot /h bash`).
  Pre-existing (`/etc/group` mtime 2026-11-01, predates this repo's work);
  an earlier handoff note claiming ubuntu was "correctly denied" the socket
  group was factually wrong. Decision: keep the membership for workflow
  continuity during the MVP window (devc, compose-on-host and all tooling
  depend on it) and revisit after the demo — candidate remediations:
  passwordless-sudo docker wrapper or rootless Docker. Risk amplifier: a
  second login user (`opc`) exists on the host; `.env` is now mode 600 to
  limit what that account can read.
- **MISTRAL_API_KEY transcript exposure — risk accepted.** A reviewer
  tooling bug printed the live key into a session transcript (host-local
  logs only). Decision: do not rotate; rationale: exposure limited to
  transcripts on this host and the API window ends 2026-12-23. If the
  transcript ever leaves the host, rotate the key in the Mistral console
  and update `~/.config/devc/env` (devcontainer picks it up via remoteEnv
  on next recreate).

## Review round 2 (2026-12-20 — three fresh reviewers: implementation / security / regression, plus a verification pass with command access)

All round-1 remediations re-verified present. New findings and dispositions
(findings are as reported by the round-1/round-2 reviewers — static analysis
unless a probe result is cited):

**Fixed in this round (docs only — no compose or script behavior changed):**
- Teardown documentation corrected (design decision 1 above, connect-script
  header, README): `docker compose down` cannot remove `findoc-rag-net` while
  the devcontainer is attached (verified live: the devcontainer is an active
  endpoint; Docker refuses network removal with active endpoints).
- Ticket 09's validation snippet no longer exports the rotated `pk-lf-test` /
  `sk-lf-test` example keys or `LANGFUSE_HOST=http://localhost:3000`; it now
  points at `.env` and labels each step host vs devcontainer (remaining
  `localhost` references are labeled host-only or inside-devcontainer).
- `.env.example` key-generation hint now uses `echo` wrappers — the previous
  hint was bare shell syntax inside a dotenv comment, which pastes as a
  constant, guessable "secret" that still satisfies the `:?` guards.
- README quick-start marks `docker compose up -d` as host-only and documents
  the clean teardown path.
- Ticket 01 carries a superseded banner for the Vibe-related acceptance
  criteria removed in `8332224`.

**Secrets committed to `.env.example` in early ticket-02 commits (found in this round):**
`94da5e7` shipped `.env.example` with non-placeholder values for
`POSTGRES_PASSWORD`, `NEXTAUTH_SECRET`, `LANGFUSE_SALT` and
`LANGFUSE_INIT_USER_PASSWORD`; `c589be9`/`afbb669` additionally carried
`pk-lf-…`/`sk-lf-…` project-key values. All were emptied in `17dac6a` (HEAD
is clean; `.env` itself was never tracked — verified), but those commits are
on `origin/main` of the **public** GitHub repo, so the values are permanently
in public history. Real secret values are deliberately not reproduced here.

Rotation verified 2026-12-20 (read-only probes; values never printed):
- `POSTGRES_PASSWORD`: old committed value **rejected** by the live database
  over the scram-sha-256 path (wrong-password control also rejected, so the
  test is valid; pg_hba applies `trust` only to local/127.0.0.1 connections
  inside the container — bridge-IP connections still require the password);
  the current `.env` value authenticates. Rotated.
- Langfuse project keys: old committed pair gets **HTTP 401** from
  `/api/public/projects`; the current `.env` pair gets **HTTP 200**. Rotated.
- `NEXTAUTH_SECRET`, `LANGFUSE_SALT`, `LANGFUSE_INIT_USER_PASSWORD`: no
  active probe available; hash comparison shows the committed values differ
  from the current live `.env` (stack recreated with current values; the
  Langfuse seed re-upserts the admin user at every boot). Treated as rotated —
  if any was ever used outside this host, rotate it in the respective system.

**Remaining low findings (accepted, not fixed):** connect-script
process-substitution failure misreported as "no devcontainer found";
pipefail + `grep -q` SIGPIPE race (unlikely at current output sizes); image
check is a case-sensitive, label-spoofable glob (daemon access ≈ root
anyway); compose `DATABASE_URL` uses bare `${POSTGRES_PASSWORD}`, coupled
invisibly to the `:?` guard on another line; `:?` enforces presence, not key
strength; SDK pin is a range (`>=2.0.0,<3`) outside the devcontainer's
`==2.60.10`; reranker first-start grace totals ~2100 s vs ~2200 s needed at
1 MB/s and `unhealthy` triggers no restart; no automated tests for the
compose stack or connect script; `forwardPorts` entries for service ports
are dead config (pre-existing, ticket 01); Langfuse healthcheck `hostname -i`
breaks if the container ever joins a second network (latent); images pinned
by tag, not digest.

## Spec conformance note

AC8 ("`docker compose up` starts all services — **app**, Qdrant, reranker,
Langfuse — with no manual configuration") is only partially covered by this
ticket, by design: the app service lands in later tickets, and first-run
requires `.env` secret generation plus one `connect-devcontainer.sh` run.
This ticket completes the **infrastructure portion of B7**; AC8 as written
remains open for the app tickets.
