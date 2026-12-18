---
status: ready
blocked-by: ["03"]
---

# 05: Hybrid Search + Metadata Filters

**Blocked by:** 03 (End-to-End RAG API)
**Status:** ready

## What to build

Upgrade the retrieval pipeline from dense-only to hybrid search (dense + BM25) with metadata pre-filtering. Users can now ask questions like "invoices over $5000 from Acme Corp in Q3" and get correctly filtered results.

## Scope

- **Metadata schema** — extend Qdrant payload with: doc_type, vendor_name, document_date, total_amount, currency
- **Metadata extraction** — parse vendor, date, amount from OCR output during ingestion (rule-based + Mistral Small for NER)
- **Query analysis** — extract filter criteria from natural language query (date ranges, amount thresholds, vendor names)
- **Hybrid search** — combine dense (semantic) + sparse (BM25) vectors in Qdrant using Reciprocal Rank Fusion
- **Metadata pre-filter** — apply Qdrant payload filters before vector search
- **Updated `/query` endpoint** — accept and process filter criteria
- **Updated `/ingest` endpoint** — extract and store metadata during ingestion

**Leaves for later:** Reranking, source document viewer, evaluation metrics for retrieval quality

## Acceptance criteria

- [ ] Ingested documents have metadata: vendor_name, document_date, total_amount, doc_type
- [ ] Query "invoices over $5000" filters by total_amount > 5000
- [ ] Query "from Acme Corp" filters by vendor_name containing "Acme"
- [ ] Query "in Q3 2024" filters by document_date in Q3 2024 range
- [ ] Hybrid search (dense + BM25) returns different/better results than dense-only for keyword-heavy queries
n- [ ] Metadata filters are applied BEFORE vector search (pre-filter, not post-filter)
- [ ] Query with no filters still works (backward compatible)
- [ ] Filter extraction accuracy: ≥80% on test set of 20 queries with known filters

## Validation

```bash
# Ingest documents with known metadata
curl -X POST http://localhost:8000/ingest -F "file=@tests/fixtures/invoice_acme_5000.pdf"
curl -X POST http://localhost:8000/ingest -F "file=@tests/fixtures/invoice_acme_3000.pdf"
curl -X POST http://localhost:8000/ingest -F "file=@tests/fixtures/invoice_beta_7000.pdf"

# Test metadata filtering
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "invoices over $5000 from Acme"}' | jq '.sources | length'
# Should return only the acme_5000 invoice

# Test hybrid search benefit
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "INV-2024-001"}' | jq .
# Should find exact invoice number via BM25
```

Covers spec behaviors: **B3** (metadata filtering), **AC4**, **AC5** (hybrid search improvement)
