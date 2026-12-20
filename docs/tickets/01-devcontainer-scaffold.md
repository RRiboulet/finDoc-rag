---
status: done
blocked-by: []
---

# 01: Devcontainer + Project Scaffold

**Blocked by:** None (can start immediately)
**Status:** done — all 13 acceptance criteria verified 2026-12-18

> **Superseded note (2026-12-20):** commit `8332224` removed Vibe from the
> image and `postCreateCommand`. The Vibe-related acceptance criteria below
> (`vibe --version`, `ls ~/.vibe/skills/`, `cat ~/.vibe/AGENTS.md`) no longer
> apply on rebuilds; all other criteria are unaffected. Equally stale: the
> Scope bullets mentioning Vibe/skills/AGENTS.md pre-installation and the
> Vibe commands in the Validation snippet below. The "Vibe + skills" framing
> in "What to build" and in the grilling-summary decision record is historical.

## What to build

A fully functional devcontainer on the VPS that runs Vibe with all project skills, plus the initial project structure. After this ticket, all development happens inside the container.

## Scope

- `.devcontainer/devcontainer.json` — container configuration
- `.devcontainer/Dockerfile` — image with Python 3.11+, Vibe, skills pre-installed
- Project directory structure (src/, tests/, docs/, etc.)
- `pyproject.toml` with all dependencies pinned
- `.env.example` with Mistral API key placeholder
- `README.md` with project overview
- Skills copied into container: all coding skills + `show-me-your-work` + `implement-spec`
- `AGENTS.md` copied into container
- Git repository initialized

**Leaves for later:** All application code, Docker Compose services, tests

## Acceptance criteria

- [ ] `devcontainer up` builds and starts the container without errors
- [ ] Inside container: `vibe --version` returns a version number
- [ ] Inside container: `ls ~/.vibe/skills/` shows all expected skills including `show-me-your-work` and `implement-spec`
- [ ] Inside container: `cat ~/.vibe/AGENTS.md` shows the coding skills configuration
- [ ] Inside container: `python --version` returns 3.11+
- [ ] Inside container: `pip list` shows llama-index, qdrant-client, streamlit, fastapi, pytest
- [ ] Inside container: can read/write files in the workspace directory
- [ ] Inside container: `git status` works (repo initialized)
- [ ] Project directory structure matches the spec's planned layout
- [ ] `docker compose` is available inside the container (for ticket 02)

## Validation

```bash
# On host: build and start devcontainer
devcontainer up --workspace-folder /path/to/finDoc-rag

# Inside container: verify environment
vibe --version
python --version
ls ~/.vibe/skills/ | grep -E "show-me-your-work|implement-spec|tdd|devcontainer"
cat ~/.vibe/AGENTS.md | head -5
python -c "import llama_index, qdrant_client, streamlit, fastapi; print('all imports OK')"
git status
docker compose version
```

Covers spec section: **Constraints** (dev environment), **Project Structure**
