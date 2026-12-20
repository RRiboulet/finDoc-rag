#!/usr/bin/env bash
# Attach the FinDoc RAG devcontainer to the compose network so the app
# running inside it can reach qdrant / reranker / langfuse by service name.
#
# RUN ON THE HOST, as a user with Docker daemon access. Inside the
# devcontainer the docker socket is denied to the ubuntu user, and root
# inside the container is root on the host (socket mount) — do not work
# around that; run this script on the host instead.
#
# Why this is needed:
#   The devcontainer shares the host Docker daemon via the socket mount, so
#   `docker compose up` creates *sibling* containers on the host — the
#   devcontainer is NOT on the compose network by default. Published ports
#   are bound to 127.0.0.1 on the host (headless-host rule), and host
#   loopback is unreachable from inside another container, so the shared
#   network is the supported path for app -> service traffic.
#
# Usage (on the host):
#   docker compose up -d          # first, so the network exists
#   ./scripts/connect-devcontainer.sh
#
# Idempotent: safe to re-run. Re-run after a devcontainer rebuild, or after
# `docker compose down` + `up` IF the network was actually removed.
# (Review 2026-12-20: while this devcontainer is attached, `down` cannot
# remove the network — Docker refuses: active endpoints — so it errors but
# the network survives with this container still attached, and no re-run is
# needed after `up`. For a clean teardown, disconnect first (find the name
# via: docker ps --filter label=devcontainer.local_folder=<repo path>):
# `docker network disconnect findoc-rag-net <devcontainer>` before `down`.)
#
# Optional args:
#   $1  network name         (default: findoc-rag-net)
#   $2  devcontainer name/ID (default: auto-discovered via the
#                              devcontainer.local_folder label, with
#                              image verification)
set -euo pipefail

NETWORK="${1:-findoc-rag-net}"

# Resolve the repo root through symlinks so the label matches the host path
# (review 2026-12-19: plain BASH_SOURCE breaks when invoked via a symlink).
SOURCE="${BASH_SOURCE[0]}"
while [ -L "$SOURCE" ]; do
  DIR="$(cd -P "$(dirname "$SOURCE")" && pwd)"
  SOURCE="$(readlink "$SOURCE")"
  [[ $SOURCE != /* ]] && SOURCE="$DIR/$SOURCE"
done
SCRIPT_DIR="$(cd -P "$(dirname "$SOURCE")" && pwd)"
LOCAL_FOLDER="$(cd "$SCRIPT_DIR/.." && pwd)"

# Pre-flight: the Docker daemon must be reachable. Without this check, a
# socket permission error was misreported as "network does not exist"
# (review 2026-12-19).
if ! docker info >/dev/null 2>&1; then
  echo "error: cannot reach the Docker daemon." >&2
  echo "Run this script ON THE HOST as a user with Docker access." >&2
  echo "(Inside the devcontainer the socket is denied to the ubuntu user;" >&2
  echo "root inside the container is root on the host — do not work around that.)" >&2
  exit 1
fi

if ! docker network inspect "$NETWORK" >/dev/null 2>&1; then
  echo "error: network '$NETWORK' does not exist yet." >&2
  echo "run 'docker compose up -d' from the repo root first." >&2
  exit 1
fi

if [ -n "${2:-}" ]; then
  DEVCONTAINER="$2"
else
  mapfile -t MATCHES < <(docker ps --filter "label=devcontainer.local_folder=${LOCAL_FOLDER}" --format '{{.ID}}')
  if [ "${#MATCHES[@]}" -eq 0 ]; then
    echo "error: no running devcontainer found for label devcontainer.local_folder=${LOCAL_FOLDER}" >&2
    echo "pass the container name/ID explicitly: $0 $NETWORK <container>" >&2
    exit 1
  fi
  if [ "${#MATCHES[@]}" -gt 1 ]; then
    echo "error: multiple containers match the devcontainer label (review 2026-12-19:" >&2
    echo "label-only discovery with head -1 could attach the wrong container):" >&2
    docker ps --filter "label=devcontainer.local_folder=${LOCAL_FOLDER}" --format '  {{.ID}} {{.Names}} {{.Image}}' >&2
    echo "pass the intended container explicitly: $0 $NETWORK <container>" >&2
    exit 1
  fi
  DEVCONTAINER="${MATCHES[0]}"
  # Verify the match is really the finDoc-rag devcontainer and not a
  # foreign container carrying a copied label (review 2026-12-19).
  IMAGE="$(docker inspect --format '{{.Config.Image}}' "$DEVCONTAINER")"
  case "$IMAGE" in
    *findoc-rag*) ;;
    *)
      echo "error: matched container '$DEVCONTAINER' runs image '$IMAGE'," >&2
      echo "which does not look like the finDoc-rag devcontainer." >&2
      echo "pass the container name/ID explicitly: $0 $NETWORK <container>" >&2
      exit 1
      ;;
  esac
fi

# Fixed-string match (review 2026-12-19: grep treated the network name as a
# regex, so metacharacters could false-positive "already attached").
if docker inspect --format '{{json .NetworkSettings.Networks}}' "$DEVCONTAINER" | grep -qF "\"${NETWORK}\""; then
  echo "ok: container '$DEVCONTAINER' is already attached to '$NETWORK'."
  exit 0
fi

docker network connect "$NETWORK" "$DEVCONTAINER"
echo "ok: attached '$DEVCONTAINER' to '$NETWORK'."
echo "app inside the devcontainer can now use: qdrant:6333, reranker:8001, langfuse:3000"
