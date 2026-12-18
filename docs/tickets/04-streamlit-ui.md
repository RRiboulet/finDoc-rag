---
status: ready
blocked-by: ["03"]
---

# 04: Streamlit UI

**Blocked by:** 03 (End-to-End RAG API)
**Status:** ready

## What to build

A Streamlit web interface where users can upload financial documents and ask questions in natural language. After this ticket, the system is demoable via browser.

## Scope

- **Streamlit app** (`src/ui/app.py`) with:
  - File upload widget for PDF documents
  - Text input for natural language queries
  - Answer display area with formatted response
  - Sources/citations display (doc_id, page, snippet)
  - Loading states during ingestion and query
- **API client** — Streamlit backend calls the FastAPI endpoints from ticket 03
- **Session state** — track uploaded documents and query history
- Basic styling (clean, professional look)
- Error display for failed ingestion/queries

**Leaves for later:** Source document viewer, advanced search filters, evaluation dashboard

## Acceptance criteria

- [ ] `streamlit run src/ui/app.py` starts the UI on port 8501
- [ ] User can upload a PDF via the file uploader
- [ ] Upload triggers ingestion via the FastAPI `/ingest` endpoint
n- [ ] Success message shows after ingestion completes
- [ ] User can type a question and submit
- [ ] Answer appears with cited sources below
- [ ] Sources show doc_id, page number, and text snippet
- [ ] Error messages display clearly if ingestion or query fails
- [ ] UI is responsive and doesn't freeze during API calls

## Validation

```bash
# Start infrastructure and API
docker compose up -d
uvicorn src.api.main:app --port 8000 &

# Start Streamlit
streamlit run src/ui/app.py

# Manual test:
# 1. Open http://localhost:8501
# 2. Upload tests/fixtures/sample_invoice.pdf
# 3. Ask "What is the total amount?"
# 4. Verify answer appears with sources
```

Covers spec behaviors: **B1** (upload via UI), **B2** (query via UI), **AC1**, **AC3**
