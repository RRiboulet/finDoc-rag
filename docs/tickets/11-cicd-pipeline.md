---
status: ready
blocked-by: ["01"]
---

# 11: CI/CD Pipeline

**Blocked by:** 01 (Devcontainer + Project Scaffold)
**Status:** ready

## What to build

GitHub Actions workflows that run tests, linting, and evaluation on every PR and push to main. Catches regressions before they reach the demo.

## Scope

- **Test workflow** (`.github/workflows/test.yml`):
  - Run pytest with coverage report
  - Run on Python 3.11
  - Upload coverage to Codecov (optional)
  - Fail PR if coverage drops below threshold
- **Lint workflow** (`.github/workflows/lint.yml`):
  - Run ruff for linting
  - Run mypy for type checking
  - Run black for format checking
- **Evaluation workflow** (`.github/workflows/eval.yml`):
  - Run RAGAS evaluation on golden set (requires Mistral API key as secret)
  - Compare metrics against baseline
  - Comment on PR with metrics delta
- **Docker build workflow** (`.github/workflows/docker.yml`):
  - Build Docker image on push to main
  - Push to GitHub Container Registry
- **Secrets management** — MISTRAL_API_KEY stored as GitHub secret
- **Status badges** — add to README

**Leaves for later:** CD (auto-deploy to HF Spaces on merge), performance benchmarking

## Acceptance criteria

- [ ] PR against main triggers test workflow
- [ ] Tests pass on Python 3.11
- [ ] Lint workflow runs and passes (ruff, mypy, black)
- [ ] Coverage report is generated and visible
- [ ] Docker image builds successfully on push to main
- [ ] Evaluation workflow runs (if MISTRAL_API_KEY secret is set)
- [ ] Status badges in README show current build status
- [ ] Failing tests block PR merge (branch protection rule)

## Validation

```bash
# Create a test PR
 git checkout -b test-ci
 echo "# test" >> README.md
 git add README.md
 git commit -m "test: trigger CI"
 git push origin test-ci

# Open PR on GitHub
# Verify: tests run, lint runs, status checks appear

# Merge and verify Docker build
 git checkout main
 git merge test-ci
 git push origin main
# Verify: Docker image builds and pushes to GHCR
```

Covers spec behaviors: **B9** (CI/CD pipeline), stretch goal from timeline decision
