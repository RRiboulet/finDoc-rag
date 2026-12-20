---
status: done
blocked-by: ["02"]
---

# 03: End-to-End RAG API (Tracer Bullet)

**Blocked by:** 02 (Docker Compose Infrastructure)
**Status:** done (2026-12-20)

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

- [x] `POST /ingest` with a sample PDF returns 200 with `{"doc_id": "...", "chunks_created": N}`
- [x] After ingestion, Qdrant collection contains the expected number of vectors
- [x] `POST /query` with a question about the ingested document returns 200 with `{"answer": "...", "sources": [...]}`
- [x] Answer is factually correct based on the document content
- [x] Sources include doc_id, page_number, and text snippet
- [x] End-to-end latency: ingest < 30s for a 5-page PDF, query < 5s
- [x] Error handling: invalid PDF returns 400, missing API key returns 500 with clear message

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

---

## Implementation notes (2026-12-20)

### Files created

| File | Purpose |
|------|---------|
| `src/api/config.py` | Settings loading with explicit empty-env-var trap handling |
| `src/api/models.py` | Pydantic request/response models |
| `src/api/main.py` | FastAPI app: `GET /health`, `POST /ingest`, `POST /query` |
| `src/ingestion/pipeline.py` | PDF → Mistral OCR → LlamaIndex chunks → Mistral Embed → Qdrant |
| `src/retrieval/search.py` | Dense vector search (query embed → Qdrant top-k) |
| `src/generation/answer.py` | Mistral Large generation with citation instructions |
| `tests/conftest.py` | Shared fixtures (settings, mock clients, minimal PDF generator) |
| `tests/test_config.py` | 17 tests — config loading, empty-var trap, placeholder rejection, int validation |
| `tests/test_ingestion.py` | 14 tests — PDF validation (magic + pypdf), OCR/chunk/embed/Qdrant, TOCTOU |
| `tests/test_retrieval.py` | 7 tests — dense search, score ordering, collection-not-found, error wrapping |
| `tests/test_generation.py` | 15 tests — answer generation, source citations, content extraction, empty-response |
| `tests/test_api.py` | 17 tests — endpoint behavior, error codes (400/404/422/500/502), DI |
| `tests/fixtures/sample_invoice.pdf` | 2-page synthetic invoice (total: $2,318.40) |
| `scripts/generate_fixture.py` | Reproducible fixture generator (fpdf2, in dev extras) |

**Test suite: 70 passed, 91% coverage. Ruff clean. Black clean.**

### Key technical decisions

1. **Empty-env-var trap handling** (`src/api/config.py`): devcontainer `remoteEnv`
   sets `MISTRAL_API_KEY=""` when the host shell lacks it. Uses `dotenv_values()`
   (not `load_dotenv()`) to parse `.env` without touching `os.environ`, avoiding
   the trap entirely. Empty/whitespace/placeholder env vars fall through to `.env`.
   Handles `export KEY=value` syntax, strips whitespace, rejects placeholders.

2. **mistralai SDK v3** import path: `from mistralai.client import Mistral`
   (not `from mistralai import Mistral`). Client is a context manager — cleanup
   via `__exit__`, not `.close()`.

3. **Mistral chat content extraction** (`_extract_text_content`): SDK v3 returns
   `message.content` as a list of content parts (ThinkChunk, TextChunk), not a
   plain string. `None` content returns `""` (not the string `"None"`), and empty
   LLM responses raise `GenerationError` → 502.

4. **Page numbers are 1-indexed**: Mistral OCR returns 0-indexed `page.index`;
   converted to 1-indexed at ingestion time for human-facing citations.

5. **PDF validation is two-tier**: magic bytes (`%PDF-`) + pypdf structural parse.
   Corrupt PDFs with valid magic bytes → 400 (not 502). Image-only PDFs (no text
   layer) → 422 `EmptyDocumentError` (not 502).

6. **Collection-not-found → 404**: `search()` checks `collection_exists()` before
   querying; `CollectionNotFoundError` maps to 404 with "Ingest a document first."

7. **TOCTOU-safe collection creation**: concurrent first ingests — if
   `create_collection` fails with "already exists", re-checks `collection_exists`
   before failing.

8. **Embedding alignment by index**: vectors are matched to chunks via the
   response's `index` field, not positional zip — guards against out-of-order
   API responses.

9. **Shared clients via lifespan**: Mistral and Qdrant clients are constructed
   once at startup and closed at shutdown (not per-request). Config errors at
   startup are logged but don't prevent boot — requests get a clear 500.

10. **Model names** (verified live 2026-12-20): `mistral-ocr-latest`,
    `mistral-embed` (dim 1024), `mistral-large-latest`.

11. **Config path** derived from `__file__` (project root), not cwd — works
    regardless of where uvicorn is launched.

### Validation results (2026-12-20, run inside devcontainer)

| AC | Result | Evidence |
|----|--------|----------|
| AC1 | PASS | HTTP 200, `doc_id=e330bd97e612`, `chunks_created=2` |
| AC2 | PASS | Qdrant `points_count: 2` after 1 ingest |
| AC3 | PASS | HTTP 200, answer + 2 sources |
| AC4 | PASS | Answer: "$2,318.40" — matches PDF TOTAL AMOUNT DUE |
| AC5 | PASS | Sources have `doc_id`, `page_number` (1-indexed), `snippet`, `score` |
| AC6 | PASS | ingest=1.65s (<30s), query=1.94s (<5s) |
| AC7a | PASS | Invalid PDF → 400; corrupt PDF (magic+broken) → 400; image-only → 422 |
| AC7b | PASS | Missing key → HTTP 500 (unit test: `TestMissingApiKey`) |
| — | PASS | Query before ingest (no collection) → 404 with clear message |

Note: validation ran inside the devcontainer (`docker exec unruffled_brown`)
since devcontainer ports are not published to the host via `docker exec`.
The app binds `0.0.0.0:8000` inside the container; Qdrant is reachable at
`qdrant:6333` on the shared `findoc-rag-net` network.

### Review findings addressed (3-axis review, 2026-12-20)

Three read-only reviewer subagents (spec, correctness, standards) reviewed the
initial implementation. All high/medium correctness findings were fixed:

- `_extract_text_content(None)` returned `"None"` → now returns `""`, empty
  responses raise `GenerationError`
- Non-integer config values raised bare `ValueError` → now `ConfigurationError`
- `export KEY=value` dotenv syntax not parsed → handled by `dotenv_values()`
- Env var values not stripped → now stripped in `_resolve()`
- Placeholder env var masked real `.env` key → placeholder check moved into
  `_resolve()`
- Page numbers 0-indexed → now 1-indexed
- Corrupt PDF (magic bytes only) → 502 → now 400 via pypdf validation
- Query before ingest → 502 → now 404 via `CollectionNotFoundError`
- Per-request client construction (connection leak) → shared clients via lifespan
- TOCTOU race on collection creation → re-check on "already exists"
- Embedding order assumed → aligned by response `index` field
- Image-only PDF → 502 → now 422 `EmptyDocumentError`
- Ruff violations (unused imports, E402, E702) → fixed
- Black formatting → applied
- Environment-dependent test → replaced with hermetic tests
- Dead code (`ErrorResponse`, dead assignment) → removed
- Hardcoded path in `generate_fixture.py` → `__file__`-relative
- `fpdf2` not in dependencies → added to dev extras

Accepted as tracer-bullet scope (deferred to later tickets): no auth (spec
non-goal), no upload size limit, no score threshold on search results, no
ingestion idempotency/dedup, async endpoints calling sync SDK clients, dense-only
search (hybrid+rerank are tickets 05+), no Streamlit UI (ticket 04).
