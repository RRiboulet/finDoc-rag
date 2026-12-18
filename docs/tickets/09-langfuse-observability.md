---
status: ready
blocked-by: ["03"]
---

# 09: Langfuse Observability

**Blocked by:** 03 (End-to-End RAG API)
**Status:** ready

## What to build

Integrate Langfuse for end-to-end observability. Every API request is traced with latency, token usage, retrieval quality, and generation details visible in the Langfuse dashboard.

## Scope

- **Langfuse SDK integration** — initialize client with host and credentials
- **Trace ingestion endpoint** — log OCR calls, chunking, embedding, storage operations
- **Trace query endpoint** — log query analysis, retrieval (with scores), reranking, generation
- **Custom metadata** — tag traces with doc_id, query_type, filter_criteria
- **Token usage tracking** — monitor Mistral API costs per request
- **Latency tracking** — per-step latency (OCR, embed, search, rerank, generate)
- **Error tracking** — capture and tag failures
- **Langfuse dashboard** — verify traces appear with correct metadata
n
**Leaves for later:** Alerting, custom dashboards, production monitoring

## Acceptance criteria

- [ ] Langfuse client initializes without errors
- [ ] `POST /ingest` creates a trace visible in Langfuse dashboard
- [ ] `POST /query` creates a trace with spans for: query_analysis, retrieval, rerank, generation
- [ ] Each span shows latency and token usage (where applicable)
- [ ] Trace metadata includes doc_id, query text, filter criteria
- [ ] Errors are captured and tagged in Langfuse
- [ ] Can filter traces by doc_id or query_type in Langfuse UI
- [ ] Total token usage per day is visible in Langfuse

## Validation

```bash
# Start full stack including Langfuse
docker compose up -d

# Start API with Langfuse enabled
export LANGFUSE_HOST=http://localhost:3000
export LANGFUSE_PUBLIC_KEY=pk-lf-test
export LANGFUSE_SECRET_KEY=sk-lf-test
uvicorn src.api.main:app --port 8000 &

# Make some requests
curl -X POST http://localhost:8000/ingest -F "file=@tests/fixtures/sample_invoice.pdf"
curl -X POST http://localhost:8000/query -H "Content-Type: application/json" -d '{"query": "test query"}'

# Open Langfuse dashboard
open http://localhost:3000
# Verify traces appear with correct spans and metadata
```

Covers spec behaviors: **B6** (Langfuse tracing), **AC7** (requests visible in dashboard)
