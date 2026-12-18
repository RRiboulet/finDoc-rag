# FinDoc RAG — Financial Document Intelligence for Factory Operations

## Objective

Build a portfolio-grade RAG system that enables factory managers and financial analysts to query financial documents (invoices, purchase orders, expense reports) using natural language. The system demonstrates advanced AI engineering skills with the Mistral stack, production-grade RAG patterns, and full observability — suitable for showcasing to AI engineering recruiters.

**Why now:** Mistral API access available until 2026-12-23. Target: working MVP within 5 days, polished portfolio piece within 1 week.

## Current behavior

Greenfield project. No existing code or infrastructure.

## Required behavior

### User Stories

1. **Document Ingestion**
   - As a user, I can upload scanned financial documents (PDF/images) via the Streamlit UI
   - The system extracts text, tables, and metadata (vendor, date, amount, doc type) using Mistral OCR API
   - Extracted content is chunked, embedded, and indexed in Qdrant with metadata filters

2. **Natural Language Query**
   - As a user, I can ask questions like "What did we spend with Vendor X last quarter?" or "Show me all invoices over $10,000 from Q3"
   - The system performs hybrid search (dense + BM25) with metadata pre-filtering
   - Results are reranked using a cross-encoder before generation
   - Mistral Large generates a cited, accurate answer

3. **Source Attribution**
   - As a user, I can see which documents and specific passages were used to generate each answer
   - I can navigate from an answer to the source document viewer

4. **Evaluation & Observability**
   - As a developer, I can run the RAGAS evaluation suite against a golden dataset
   - As a developer, I can trace every request through Langfuse (latency, token usage, retrieval quality)

### Numbered Behaviors

| # | Behavior | Priority |
|---|----------|----------|
| B1 | Upload PDF/image → OCR → structured chunks in Qdrant | P0 |
| B2 | Query → hybrid search → rerank → cited answer | P0 |
| B3 | Metadata filtering (date range, amount threshold, vendor) | P0 |
| B4 | Source document viewer with highlighted passages | P1 |
| B5 | RAGAS evaluation dashboard | P1 |
| B6 | Langfuse tracing integrated | P1 |
| B7 | Docker Compose one-command startup | P0 |
| B8 | HuggingFace Spaces deployment | P2 |
| B9 | CI/CD pipeline (GitHub Actions) | P2 |

## Non-goals

- Multi-language support (English only for MVP)
- User authentication / multi-tenancy
- Real-time document collaboration
- Mobile-responsive design (desktop-first Streamlit)
- Self-hosted LLM inference (using Mistral API per locked design)
- Support for handwritten documents (printed/typed only)

## Constraints

| Category | Constraint |
|----------|-----------|
| **API window** | Mistral API access expires 2026-12-23 |
| **Timeline** | MVP in 5 days, polished in 1 week |
| **Cost** | Mistral API costs covered until 23/12; self-hosted components (Qdrant, reranker, Langfuse) run free in Docker |
| **Language** | Python 3.11+ |
| **Deployment** | Docker Compose locally; HuggingFace Spaces for cloud demo |
| **Data** | Public datasets (SROIE, CORD) + synthetic QA pairs; no real proprietary data |
| **Performance** | Query latency < 3s p95 (excluding OCR); OCR < 10s per page |

## Design decisions

### Architecture Overview

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│  Streamlit  │────▶│  FastAPI     │────▶│  Qdrant     │
│  Frontend   │◀────│  Backend     │◀────│  Vector DB  │
└─────────────┘     └──────────────┘     └─────────────┘
                           │                    │
                           ▼                    ▼
                    ┌──────────────┐     ┌─────────────┐
                    │   LlamaIndex │────▶│ bge-reranker│
                    │  Orchestrator│     │  (local)    │
                    └──────────────┘     └─────────────┘
                           │
           ┌───────────────┼───────────────┐
           ▼               ▼               ▼
    ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
    │ Mistral OCR │ │Mistral Embed│ │Mistral Large│
    │    API      │ │    API      │ │    API      │
    └─────────────┘ └─────────────┘ └─────────────┘
           │                               │
           ▼                               ▼
    ┌─────────────────────────────────────────────┐
    │              Langfuse                       │
    │         (Observability)                     │
    └─────────────────────────────────────────────┘
```

### Key Decisions (Locked)

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **OCR** | Mistral OCR API | Best-in-class document understanding; tight Mistral integration; API access already paid for |
| **LLM** | Mistral Large (API) | Complex financial reasoning requires largest model; API access available |
| **Embeddings** | Mistral Embed (API) | Native Mistral integration; consistent with all-API strategy for V1 |
| **Orchestration** | LlamaIndex | Purpose-built for RAG over documents; superior table/structured data handling vs LangChain |
| **Vector DB** | Qdrant | Best-in-class metadata filtering (critical for financial queries); Rust performance; open source |
| **Reranker** | `bge-reranker-large` (self-hosted) | State-of-the-art cross-encoder; zero marginal cost; runs in Docker |
| **Frontend** | Streamlit | Fastest iteration for portfolio demo; Python-native; sufficient polish for MVP |
| **Observability** | Langfuse | Open source; LLM-native tracing; self-hostable; LlamaIndex SDK support |
| **Evaluation** | RAGAS + custom golden set | Industry-standard metrics + domain-specific validation |
| **Deployment** | Docker Compose + HF Spaces | Local reproducibility + one-click cloud demo |

### RAG Pipeline Details

**Ingestion:**
1. Document upload → Mistral OCR API → markdown/structured output
2. LlamaIndex parsing → node creation with metadata extraction (vendor, date, amount, doc_type, line_items)
3. Mistral Embed API → vector embeddings
4. Qdrant upsert with payload (metadata + text + embedding)

**Query:**
1. Query analysis → extract metadata filters (date range, amount, vendor) via Mistral Small or rule-based
2. Hybrid search in Qdrant: dense (semantic) + sparse (BM25) with Reciprocal Rank Fusion
3. Metadata pre-filter applied before vector search
4. Cross-encoder rerank (`bge-reranker-large`) on top-K results
5. Mistral Large generation with retrieved context + citation instructions

**Metadata Schema (Qdrant payload):**
```python
{
    "doc_id": str,
    "doc_type": "invoice" | "purchase_order" | "expense_report",
    "vendor_name": str,
    "document_date": str (ISO 8601),
    "total_amount": float,
    "currency": str,
    "line_items": list[dict],
    "page_number": int,
    "chunk_text": str,
    "chunk_index": int
}
```

### Data Strategy

| Data Type | Source | Purpose |
|-----------|--------|---------|
| OCR training/eval | SROIE, CORD datasets | Benchmark OCR accuracy; real-world document variety |
| RAG evaluation | Synthetic QA pairs (Mistral Large generated) + ~50 hand-crafted golden questions | Measure retrieval and generation quality |
| Demo corpus | Synthetic invoices/POs generated via Mistral Large + public samples | Populate demo environment |

### Evaluation Framework

**RAGAS metrics:**
- Faithfulness (answer grounded in context)
- Answer relevancy (addresses the question)
- Context precision (retrieved chunks are relevant)
- Context recall (all relevant chunks retrieved)

**Custom metrics:**
- Numerical accuracy (correct extraction of amounts, dates)
- Citation accuracy (correct source attribution)
- Metadata filter accuracy (correct filter extraction from query)

## Test seams

| Seam | What it tests | Why here |
|------|--------------|----------|
| `POST /ingest` | OCR → chunk → embed → index pipeline | Highest-value integration point; tests full ingestion flow |
| `POST /query` | Hybrid search → rerank → generate pipeline | Core RAG behavior; tests retrieval quality and generation |
| `evaluate()` function | RAGAS + custom metrics against golden set | Regression prevention; measurable quality gate |
| Metadata filter extraction | Query → filter object parsing | Critical for financial use case; isolated logic |

**Prior art:** None (greenfield). Test framework: `pytest` + `pytest-asyncio` for async endpoints.

## Acceptance criteria

- [ ] **AC1** (B1): Upload a PDF invoice via Streamlit → within 30s, document is queryable
- [ ] **AC2** (B1): OCR correctly extracts vendor name, date, and total amount from SROIE test samples (≥90% field-level accuracy)
- [ ] **AC3** (B2): Natural language query returns answer with cited sources in < 3s p95
- [ ] **AC4** (B3): Query "invoices over $5000 from Acme Corp in Q3" correctly filters by amount, vendor, and date range
- [ ] **AC5** (B2): Hybrid search + rerank improves context precision by ≥15% vs dense-only baseline (measured via RAGAS)
- [ ] **AC6** (B5): RAGAS evaluation runs end-to-end and produces a metrics report
- [ ] **AC7** (B6): All requests visible in Langfuse dashboard with latency and token counts
- [ ] **AC8** (B7): `docker compose up` starts all services (app, Qdrant, reranker, Langfuse) with no manual configuration
- [ ] **AC9** (B8): Live demo accessible via HuggingFace Spaces URL
- [ ] **AC10** (B4): User can click a citation → view source document page with highlighted passage

## Verification

```bash
# Start all services
docker compose up -d

# Run ingestion smoke test
curl -X POST http://localhost:8000/ingest \
  -F "file=@tests/fixtures/sample_invoice.pdf"

# Run query smoke test
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is the total amount of invoice INV-2024-001?"}'

# Run evaluation suite
python -m evaluations.run_ragas --golden-set data/golden_qa.jsonl

# Run unit + integration tests
pytest tests/ -v --cov=src

# Check Langfuse traces
open http://localhost:3000  # Langfuse dashboard
```

## Open assumptions

| Assumption | Risk | Owner | Mitigation |
|------------|------|-------|------------|
| Mistral API model names (`mistral-large-latest`, `mistral-embed`, OCR endpoint) | Low — names may change | Developer | Check Mistral docs at implementation time; use `latest` aliases |
| SROIE/CORD dataset licensing permits use in portfolio project | Medium — may have restrictions | Developer | Verify licenses; fall back to fully synthetic data if needed |
| HuggingFace Spaces free tier supports Docker + sufficient memory for Qdrant + reranker | Medium — may need upgrade | Developer | Test deployment early; fallback to Streamlit Cloud or Railway |
| `bge-reranker-large` runs acceptably on VPS hardware (no GPU) | Medium — may be slow on CPU | Developer | Benchmark early; fall back to smaller reranker (`bge-reranker-base`) if needed |
| Devcontainer with Vibe pre-installed can be built on target VPS | Low — standard devcontainer feature | Developer | Test devcontainer build as first implementation step |
| 5-day timeline is sufficient for MVP scope | High — aggressive for full feature set | User | Cut P2 features (HF Spaces, CI/CD) if timeline slips; focus on P0/P1 |

## Project Structure (Planned)

```
finDoc-rag/
├── .devcontainer/
│   ├── devcontainer.json
│   └── Dockerfile
├── docker-compose.yml
├── Dockerfile
├── src/
│   ├── api/              # FastAPI routes
│   ├── ingestion/        # OCR + chunking + embedding pipeline
│   ├── retrieval/        # Hybrid search + reranking
│   ├── generation/       # Mistral Large integration
│   ├── evaluation/       # RAGAS + custom metrics
│   └── ui/               # Streamlit app
├── tests/
│   ├── fixtures/         # Sample documents
│   ├── unit/
│   └── integration/
├── evaluations/
│   ├── golden_qa.jsonl
│   └── run_ragas.py
├── data/
│   ├── raw/              # Original documents
│   └── processed/        # Chunked/embedded data
├── docs/
│   └── specs/
├── .github/
│   └── workflows/        # CI/CD (stretch)
├── pyproject.toml
├── README.md
└── .env.example
```
