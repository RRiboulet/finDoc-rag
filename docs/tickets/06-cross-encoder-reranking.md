---
status: ready
blocked-by: ["05"]
---

# 06: Cross-encoder Reranking

**Blocked by:** 05 (Hybrid Search + Metadata Filters)
**Status:** ready

## What to build

Add a cross-encoder reranking step between retrieval and generation. The reranker scores each retrieved chunk against the query and reorders results by relevance before sending to Mistral Large.

## Scope

- **Reranker service integration** — connect to the `bge-reranker-large` service from ticket 02
- **Reranking pipeline** — after hybrid search returns top-K (e.g., K=20), rerank to top-N (e.g., N=5)
- **Batch reranking** — score all query-chunk pairs in one batch for efficiency
- **Updated `/query` endpoint** — add reranking step before generation
- **Configurable parameters** — top-K retrieve, top-N rerank, reranker model name
- **Fallback** — if reranker service is down, proceed without reranking (graceful degradation)

**Leaves for later:** Evaluation metrics comparing reranked vs non-reranked results, source document viewer

## Acceptance criteria

- [ ] Reranker service is called on every query (visible in logs)
- [ ] Top-K (20) chunks are reranked to top-N (5) before generation
- [ ] Reranking improves context precision by ≥15% vs no reranking (measured on test set)
- [ ] Query latency increase from reranking is < 500ms p95
- [ ] If reranker is unavailable, query still succeeds (fallback to hybrid search order)
- [ ] Reranker scores are logged for debugging

## Validation

```bash
# Ensure reranker is running
docker compose ps | grep reranker
curl http://localhost:8001/health

# Run query with reranking
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the payment terms for invoice INV-2024-001?"}' | jq .

# Compare: query with reranking disabled (via env var or config)
RERANK_ENABLED=false curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the payment terms for invoice INV-2024-001?"}' | jq .

# Measure latency difference
# Run evaluation on test set to measure context precision improvement
python -m evaluations.compare_reranking
```

Covers spec behaviors: **B2** (improved retrieval quality), **AC5** (reranking improves precision)
