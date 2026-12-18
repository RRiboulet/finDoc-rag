# Grilling Summary — FinDoc RAG Design Decisions

**Date:** 2026-12-18
**Session:** Design interview (4 rounds, 17 questions)
**Outcome:** Full design tree settled, zero open assumptions

---

## Round 1 — Foundation

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| Q1 | Core use case | **B) Financial Document Intelligence** | Clearest ROI story, well-defined document types, natural OCR+RAG fit, structured data showcases advanced RAG |
| Q2 | Mistral model strategy | **C) Hybrid** (later overridden by Q10) | Originally: API for heavy lifting, self-hosted for embeddings |
| Q3 | OCR approach | **A) Mistral OCR API** | Native Mistral solution, tight integration, API access already available |
| Q4 | Target audience | **A) Portfolio piece for job applications** | Shapes everything: code quality, docs, demo polish, ADRs matter |

## Round 2 — Architecture Stack

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| Q5 | Vector database | **A) Qdrant** | Best-in-class metadata filtering for financial queries, Rust performance, open source |
| Q6 | Orchestration | **B) LlamaIndex** | Purpose-built for RAG over documents, superior table handling vs LangChain |
| Q7 | Data strategy | **C) Hybrid** (public + synthetic) | SROIE/CORD for OCR eval credibility + synthetic QA pairs for controlled RAG eval |
| Q8 | Demo interface | **A) Streamlit** | Fastest iteration for portfolio; focus effort on RAG pipeline not frontend |
| Q9 | Mistral models | **A) All-API** (Large + Embed + OCR) | Initially chose all-API for simplicity |

## Round 3 — Advanced Features & Deployment

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| Q10 | Resolve Q2/Q9 contradiction | **A) All-API** | User has Mistral API access until 2026-12-23; fast iteration > cost optimization for V1 |
| Q11 | Evaluation strategy | **C) Both** (RAGAS + custom) | RAGAS for credibility + custom golden set for domain expertise |
| Q12 | Deployment target | **C) Both** (Docker + cloud) | Docker Compose for local + HuggingFace Spaces for one-click demo |
| Q13 | Advanced RAG features | **D) All** (hybrid + rerank + metadata) | Financial docs demand metadata filtering; hybrid handles exact figures; rerank improves precision |
| Q14 | Timeline | **B) One week** + CI/CD + observability stretch | Enough for quality without scope creep; ship polished in 7 days |

## Round 4 — Final Gaps

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| Q15 | Reranker | **A) Self-hosted cross-encoder** (`bge-reranker-large`) | Zero marginal cost, SOTA for English, runs in Docker |
| Q16 | Observability | **A) Langfuse** | Open source, LLM-native tracing, self-hostable, LlamaIndex SDK support |
| Q17 | Cloud demo host | **B) HuggingFace Spaces** | Target audience (AI recruiters) browses HF daily; signals ML engineer |

## Post-Grilling Additions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Dev environment | **Devcontainer on VPS with Vibe + skills** | Isolated, reproducible environment; agent works inside container |
| Additional skills | **`show-me-your-work` + `implement-spec`** | From RRiboulet/my-agent-setup; decision trail + spec-driven implementation |
| Documentation | **All docs inside project directory** | Grilling summary, spec, tickets all mounted into devcontainer |

---

## Key Trade-offs Accepted

1. **All-API over hybrid** — Higher API costs accepted for development speed. API access is free until 23/12. Can optimize to self-hosted embeddings in V2 and blog about the cost comparison.

2. **Streamlit over React** — Faster iteration accepted over UI polish. Can upgrade frontend in V2 if needed.

3. **Monolithic API over microservices** — Single FastAPI backend accepted for MVP simplicity. Can split ingestion/query into separate services in V2.

4. **5-day MVP timeline** — Aggressive. P2 features (HF Spaces, CI/CD) may be cut if timeline slips. P0/P1 features are non-negotiable.

## Design Tree Root

```
FinDoc RAG Portfolio Project
├── Use Case: Financial Document Intelligence
│   ├── Documents: Invoices, POs, expense reports
│   ├── Users: Factory managers, financial analysts
│   └── Queries: Spend analysis, vendor tracking, anomaly detection
├── Stack: Mistral + Open Source
│   ├── OCR: Mistral OCR API
│   ├── LLM: Mistral Large API
│   ├── Embeddings: Mistral Embed API
│   ├── Orchestration: LlamaIndex
│   ├── Vector DB: Qdrant
│   ├── Reranker: bge-reranker-large (self-hosted)
│   ├── Frontend: Streamlit
│   └── Observability: Langfuse
├── RAG Pipeline: Advanced
│   ├── Ingestion: OCR → parse → embed → store
│   ├── Retrieval: Hybrid (dense + BM25) + metadata pre-filter
│   ├── Reranking: Cross-encoder
│   └── Generation: Mistral Large with citations
├── Quality: RAGAS + custom golden set
├── Deployment: Docker Compose + HuggingFace Spaces
└── Dev Env: Devcontainer on VPS with Vibe + skills
```
