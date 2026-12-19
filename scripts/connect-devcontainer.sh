#!/usr/bin/env bash
# Attach the FinDoc RAG devcontainer to the compose network so the app
# running inside it can reach qdrant / reranker / langfuse by service name.
#
# Why this is needed:
#   The devcontainer shares the host Docker daemon via the socket mount, so
#   `docker compose up` creates *sibling* containers on the host — the
#   devcontainer is NOT on the compose network by default. Published ports
#   are bound to 127.0.0.1 on the host (headless-host rule), and host
#   loopback is unreachable from inside another container, so the shared
#   network is the supported path for app -> service traffic.
#
# Usage:
#   docker compose up -d          # first, so the network exists
#   ./scripts/connect-devcontainer.sh
#
# Idempotent: safe to re-run. Re-run after `docker compose down` + `up`
# (down removes the network) and after a devcontainer rebuild.
#
# Optional args:
#   $1  network name       (default: findoc-rag-net)
#   $2  devcontainer name/ID (default: auto-discovered via the
#                            devcontainer.local_folder label)
set -euo pipefail

NETWORK="${1:-findoc-rag-net}"
LOCAL_FOLDER="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ! docker network inspect "$NETWORK" >/dev/null 2>&1; then
  echo "error: network '$NETWORK' does not exist yet." >&2
  echo "run 'docker compose up -d' from the repo root first." >&2
  exit 1
fi

if [ -n "${2:-}" ]; then
  DEVCONTAINER="$2"
else
  DEVCONTAINER="$(docker ps --filter "label=devcontainer.local_folder=${LOCAL_FOLDER}" --format '{{.ID}}' | head -1)"
  if [ -z "$DEVCONTAINER" ]; then
    echo "error: no running devcontainer found for label devcontainer.local_folder=${LOCAL_FOLDER}" >&2
    echo "pass the container name/ID explicitly: $0 $NETWORK <container>" >&2
    exit 1
  fi
fi

if docker inspect --format '{{json .NetworkSettings.Networks}}' "$DEVCONTAINER" | grep -q "\"${NETWORK}\""; then
  echo "ok: container '$DEVCONTAINER' is already attached to '$NETWORK'."
  exit 0
fi

docker network connect "$NETWORK" "$DEVCONTAINER"
echo "ok: attached '$DEVCONTAINER' to '$NETWORK'."
echo "app inside the devcontainer can now use: qdrant:6333, reranker:8001, langfuse:3000"
