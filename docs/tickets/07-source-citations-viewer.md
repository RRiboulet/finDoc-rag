---
status: ready
blocked-by: ["04", "06"]
---

# 07: Source Citations + Document Viewer

**Blocked by:** 04 (Streamlit UI), 06 (Cross-encoder Reranking)
**Status:** ready

## What to build

Users can click on a citation in the Streamlit UI to view the original document page with the referenced passage highlighted. This closes the loop between answer and source evidence.

## Scope

- **Document storage** — save original PDFs to disk during ingestion (organized by doc_id)
- **Citation linking** — each source in the API response includes a reference to the stored document and page number
- **Streamlit document viewer** — embedded PDF viewer or page image display
- **Passage highlighting** — highlight the specific text chunk that was cited
- **UI integration** — clickable citations in the answer display that open the document viewer
- **Navigation** — prev/next page buttons, close button to return to query view

**Leaves for later:** Advanced annotation tools, multi-document comparison view

## Acceptance criteria

- [ ] Original PDFs are saved to `data/raw/{doc_id}.pdf` during ingestion
- [ ] Each citation in the UI is clickable
- [ ] Clicking a citation opens a document viewer showing the correct page
- [ ] The cited passage is visually highlighted on the page
- [ ] User can navigate between pages of the document
- [ ] User can close the viewer and return to the query interface
- [ ] Document viewer works for multi-page PDFs

## Validation

```bash
# Start full stack
docker compose up -d
uvicorn src.api.main:app --port 8000 &
streamlit run src/ui/app.py

# Manual test:
# 1. Upload a multi-page PDF
# 2. Ask a question that references page 2
# 3. Click the citation
# 4. Verify page 2 is displayed with the relevant passage highlighted
# 5. Navigate to page 1 and back
# 6. Close viewer and verify return to query interface
```

Covers spec behaviors: **B4** (source document viewer), **AC10** (click citation → view source)
