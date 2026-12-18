---
status: ready
blocked-by: ["04"]
---

# 10: HuggingFace Spaces Deployment

**Blocked by:** 04 (Streamlit UI)
**Status:** ready

## What to build

Deploy the Streamlit app to HuggingFace Spaces for a live public demo URL. Recruiters can try the system without cloning the repo.

## Scope

- **HF Spaces configuration** — `README.md` with YAML frontmatter for Spaces
- **Dockerfile for Spaces** — optimized for HF Spaces environment
- **Secrets management** — Mistral API key stored as HF Space secret
- **Qdrant cloud** — use Qdrant Cloud free tier (or embedded Qdrant for demo)
- **Reranker** — use HF Inference API or lightweight local model for Spaces
- **Data persistence** — handle ephemeral filesystem on Spaces
- **Demo dataset** — pre-load sample invoices so the demo works out of the box
- **Custom domain** (optional) — connect a custom URL if desired

**Leaves for later:** Custom domain, advanced scaling, monitoring

## Acceptance criteria

- [ ] HF Space builds successfully from the repository
- [ ] Space starts and Streamlit UI is accessible at the .hf.space URL
- [ ] Mistral API key is correctly injected from HF Secrets
- [ ] Sample documents are pre-loaded and queryable
- [ ] Users can upload new documents and query them
- [ ] Citations and source viewer work in the deployed version
- [ ] Space auto-rebuilds on git push to main
- [ ] Demo URL is added to project README

## Validation

```bash
# Push to HF Spaces (after initial setup)
git remote add hf https://huggingface.co/spaces/<username>/findoc-rag
git push hf main

# Wait for build, then:
# 1. Open https://huggingface.co/spaces/<username>/findoc-rag
# 2. Verify Streamlit UI loads
# 3. Upload a test PDF
# 4. Ask a question
# 5. Verify answer with citations
# 6. Click citation to view source document
```

Covers spec behaviors: **B8** (HF Spaces deployment), **AC9** (live demo accessible)
