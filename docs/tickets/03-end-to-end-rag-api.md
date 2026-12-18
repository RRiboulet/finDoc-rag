---
status: ready
blocked-by: ["02"]
---

# 03: End-to-End RAG API (Tracer Bullet)

**Blocked by:** 02 (Docker Compose Infrastructure)
**Status:** ready

## What to build

The minimal end-to-end RAG path: upload a PDF via API → OCR → embed → store in Qdrant → query via API → dense search → Mistral Large → return cited answer. This is the tracer bullet — the simplest possible working RAG system.

## Scope

- **FastAPI backend** with two endpoints:
  - `POST /ingest` — accepts PDF upload, calls Mistral OCR, chunks with LlamaIndex, embeds with Mistral Embed, stores in Qdrant
  - `POST /query` — accepts question, searches Qdrant (dense only), sends context to Mistral Large, returns answer with source chunks
- **LlamaIndex integration** for document parsing and node creation
- **Mistral OCR API** client for document digitization
- **Mistral Embed API** client for vector embeddings
- **Mistral Large API** client for answer generation
- **Qdrant client** for vector storage and retrieval
- Basic metadata extraction (doc_id, page_number, chunk_text)
- Simple citation format (doc_id + page_number + text snippet)
- `.env` handling for Mistral API key

**Leaves for later:** Hybrid search, metadata filtering, reranking, Streamlit UI, evaluation, observability

## Acceptance criteria

- [ ] `POST /ingest` with a sample PDF returns 200 with `{"doc_id": "...", "chunks_created": N}`
- [ ] After ingestion, Qdrant collection contains the expected number of vectors
- [ ] `POST /query` with a question about the ingested document returns 200 with `{"answer": "...", "sources": [...]}`
- [ ] Answer is factually correct based on the document content
- [ ] Sources include doc_id, page_number, and text snippet
- [ ] End-to-end latency: ingest < 30s for a 5-page PDF, query < 5s
- [ ] Error handling: invalid PDF returns 400, missing API key returns 500 with clear message

## Validation

```bash
# Start infrastructure
docker compose up -d

# Start the API
uvicorn src.api.main:app --reload --port 8000 &

# Ingest a test document
curl -X POST http://localhost:8000/ingest \
  -F "file=@tests/fixtures/sample_invoice.pdf" \
  | jq .

# Query the document
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the total amount on this invoice?"}' \
  | jq .

# Verify Qdrant has data
curl http://localhost:6333/collections/finDoc_rag/points/count
```

Covers spec behaviors: **B1** (upload → OCR → chunks), **B2** (query → search → answer), **AC1**, **AC3**
