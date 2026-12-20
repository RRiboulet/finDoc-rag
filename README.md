# FinDoc RAG

Financial Document Intelligence for Factory Operations — a portfolio-grade RAG system built with the Mistral stack.

**Repository:** https://github.com/RRiboulet/finDoc-rag
**Docker Image:** `ghcr.io/rriboulet/findoc-rag:latest`

## Overview

FinDoc RAG enables factory managers and financial analysts to query financial documents (invoices, purchase orders, expense reports) using natural language. Built as a portfolio piece showcasing advanced AI engineering skills.

## Stack

| Layer | Technology |
|-------|-----------|
| OCR | Mistral OCR API |
| LLM | Mistral Large (API) |
| Embeddings | Mistral Embed (API) |
| Orchestration | LlamaIndex |
| Vector DB | Qdrant |
| Reranker | bge-reranker-large (self-hosted) |
| Frontend | Streamlit |
| Observability | Langfuse |
| Deployment | Docker Compose + HuggingFace Spaces |

## Quick Start

### Option A: Use the pre-built devcontainer image

```bash
# Pull the image
docker pull ghcr.io/rriboulet/findoc-rag:latest

# Or use with devcontainer CLI
devcontainer up --workspace-folder . --image ghcr.io/rriboulet/findoc-rag:latest
```

### Option B: Build from source

```bash
# Clone and enter directory
git clone https://github.com/RRiboulet/finDoc-rag.git
cd finDoc-rag

# Copy environment file, restrict its permissions (it holds live secrets;
# this host has more than one login user), and fill in the values
cp .env.example .env
chmod 600 .env
# Edit .env: fill in every empty secret (compose refuses to start while
# any is empty) — see the generation commands in .env.example.
# NOTE on MISTRAL_API_KEY: inside the devcontainer the key does NOT come
# from .env — it is delivered from the HOST environment via remoteEnv
# (~/.config/devc/env on this host; see ticket 02 notes). .env's
# MISTRAL_API_KEY is only used when running the app directly on the host.

# Start infrastructure (Qdrant, reranker, Langfuse + Postgres)
# Run this ON THE HOST (inside the devcontainer the docker socket is denied).
# NOTE: the compose stack assumes a SINGLE checkout of this repo on the
# Docker daemon (fixed project/container/network names).
docker compose up -d

# If the app runs inside the devcontainer (default workflow), attach it to
# the compose network once so it can reach services by name.
# Run this ON THE HOST (inside the devcontainer the docker socket is denied):
./scripts/connect-devcontainer.sh

# Teardown (review 2026-12-20): while the devcontainer is running and
# attached, `down` cannot remove the findoc-rag-net network (active
# endpoints) and errors — benign: after `up` the devcontainer is still
# attached, so no script re-run is needed UNLESS the network was actually
# removed (a stopped devcontainer has no active endpoint, so `down` can
# remove it — re-run the script after `up` in that case). For a clean
# teardown, disconnect first (run on the host, from the repo root; find the
# container name via its label):
#   docker ps --filter label=devcontainer.local_folder="$PWD" --format '{{.Names}}'
#   docker network disconnect findoc-rag-net <devcontainer>
#   docker compose down

# Note: the reranker's first start downloads the bge-reranker model
# (~2.2GB) into a named volume; later starts are fast.

# --- App code lands in later tickets; these do not run yet: ---
# Start the API
# uvicorn src.api.main:app --reload --port 8000
# Start the UI (in another terminal)
# streamlit run src/ui/app.py
```

Once the app tickets land, open http://localhost:8501 to use the application.
The infrastructure endpoints available today: Qdrant dashboard at
http://localhost:6333/dashboard, reranker at http://localhost:8001,
Langfuse UI at http://localhost:3000.

## Development

This project uses a devcontainer for consistent development environments:

```bash
devcontainer up --workspace-folder .
devcontainer exec --workspace-folder . bash
```

## Project Structure

```
finDoc-rag/
├── .devcontainer/          # Devcontainer configuration
├── docs/
│   ├── specs/              # Technical specifications
│   ├── decisions/          # Design decision records
│   └── tickets/            # Implementation tickets
├── src/
│   ├── api/                # FastAPI routes
│   ├── ingestion/          # OCR + chunking + embedding
│   ├── retrieval/          # Hybrid search + reranking
│   ├── generation/         # Mistral Large integration
│   ├── evaluation/         # RAGAS + custom metrics
│   └── ui/                 # Streamlit app
├── tests/                  # Test suite
├── evaluations/            # Evaluation scripts and golden sets
├── data/                   # Document storage
└── docker-compose.yml      # Infrastructure services
```

## Documentation

- [Technical Spec](docs/specs/2026-12-18-findoc-rag-mvp.md)
- [Design Decisions](docs/decisions/2026-12-18-grilling-summary.md)
- [Implementation Tickets](docs/tickets/)

## License

MIT
