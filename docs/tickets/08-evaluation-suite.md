---
status: ready
blocked-by: ["06"]
---

# 08: Evaluation Suite (RAGAS + Golden Set)

**Blocked by:** 06 (Cross-encoder Reranking)
**Status:** ready

## What to build

A comprehensive evaluation framework that measures RAG quality using RAGAS metrics and a custom golden dataset. Produces a metrics report that proves the system works.

## Scope

- **Golden dataset** — ~50 question-answer pairs with known correct answers and expected source documents
  - Generated via Mistral Large (synthetic) + hand-crafted for domain specificity
  - Covers: simple fact retrieval, numerical reasoning, multi-document queries, metadata-filtered queries
- **RAGAS integration** — faithfulness, answer relevancy, context precision, context recall
- **Custom metrics**:
  - Numerical accuracy (correct extraction of amounts, dates)
  - Citation accuracy (correct source attribution)
  - Metadata filter accuracy (correct filter extraction from query)
- **Evaluation runner** — script that runs all queries, collects responses, computes metrics
- **Report generator** — produces a markdown/HTML report with metrics and failure analysis
- **Baseline comparison** — compare full pipeline vs ablations (no rerank, no hybrid, dense-only)

**Leaves for later:** Continuous evaluation in CI/CD, production monitoring dashboards

## Acceptance criteria

- [ ] Golden dataset exists at `evaluations/golden_qa.jsonl` with ≥50 entries
- [ ] `python -m evaluations.run_ragas` runs end-to-end without errors
- [ ] RAGAS metrics computed: faithfulness, answer_relevancy, context_precision, context_recall
- [ ] Custom metrics computed: numerical_accuracy, citation_accuracy, filter_accuracy
- [ ] Report generated at `evaluations/report.md` with all metrics
- [ ] Baseline comparison shows full pipeline outperforms ablations
- [ ] Overall faithfulness score ≥0.85, context precision ≥0.75
- [ ] Failure cases are listed with analysis

## Validation

```bash
# Run full evaluation
python -m evaluations.run_ragas --golden-set evaluations/golden_qa.jsonl

# Check report
cat evaluations/report.md

# Run ablation study
python -m evaluations.ablation_study

# Verify metrics meet thresholds
python -m evaluations.check_thresholds --faithfulness 0.85 --context-precision 0.75
```

Covers spec behaviors: **B5** (RAGAS evaluation), **AC6** (evaluation runs end-to-end), **AC5** (measurable improvement)
