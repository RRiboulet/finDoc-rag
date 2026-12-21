"""Application settings with explicit handling of the empty-env-var trap.

The trap (ticket 01): devcontainer ``remoteEnv`` sets ``MISTRAL_API_KEY`` to
an empty string when the host shell does not export it. python-dotenv with
``override=False`` (the default) will NOT replace an existing-but-empty
environment variable, so a naive ``load_dotenv()`` leaves the key empty even
when ``.env`` contains a real value.

This module resolves each setting by checking, in order:
  1. the process environment (non-empty, non-placeholder values only),
  2. the ``.env`` file at the project root (parsed with python-dotenv),
  3. a built-in default.

An empty-string or placeholder-valued environment variable is treated as
"unset" and falls through to the .env file — this is the explicit trap
handling.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

# Placeholder values that must never be accepted as real secrets.
# All entries are lowercase — _is_placeholder() lowercases input before checking.
_PLACEHOLDER_VALUES = frozenset({"your_api_key_here", "changeme", "todo", "xxx"})

# Project root = parents[2] of this file: src/api/config.py -> src/api -> src -> root
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_ENV_FILE = _PROJECT_ROOT / ".env"


class ConfigurationError(Exception):
    """Raised when a required setting is missing or invalid."""


def _is_placeholder(value: str) -> bool:
    """Check if a value is a known placeholder that should be rejected."""
    return value.strip().lower() in _PLACEHOLDER_VALUES


def _resolve(
    key: str,
    env: dict[str, str],
    file_values: dict[str, str],
    default: str | None = None,
) -> str | None:
    """Resolve a setting: valid env var > .env file > default.

    Env vars that are empty, whitespace-only, or known placeholders are
    treated as unset (the trap) and fall through to the .env file.
    Values are stripped of surrounding whitespace.
    """
    env_val = env.get(key)
    if env_val and env_val.strip() and not _is_placeholder(env_val):
        return env_val.strip()
    file_val = file_values.get(key)
    if file_val and file_val.strip() and not _is_placeholder(file_val):
        return file_val.strip()
    return default


def _resolve_int(
    key: str,
    env: dict[str, str],
    file_values: dict[str, str],
    default: int,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    """Resolve an integer setting with optional range validation.

    Raises ConfigurationError on non-integer values or values outside
    [min_value, max_value]. Range errors are caught at startup, not at
    request time.
    """
    raw = _resolve(key, env, file_values, str(default))
    try:
        value = int(raw)  # type: ignore[arg-type]
    except (ValueError, TypeError) as e:
        raise ConfigurationError(f"{key} must be an integer, got {raw!r}") from e
    if min_value is not None and value < min_value:
        raise ConfigurationError(f"{key} must be >= {min_value}, got {value}")
    if max_value is not None and value > max_value:
        raise ConfigurationError(f"{key} must be <= {max_value}, got {value}")
    return value


@dataclass(frozen=True)
class Settings:
    """Application settings, resolved from env + .env + defaults."""

    mistral_api_key: str
    qdrant_host: str = "qdrant"
    qdrant_port: int = 6333
    qdrant_collection: str = "finDoc_rag"
    ocr_model: str = "mistral-ocr-latest"
    embed_model: str = "mistral-embed"
    llm_model: str = "mistral-large-latest"
    embed_dimension: int = 1024
    top_k: int = 5
    chunk_size: int = 512
    chunk_overlap: int = 50
    max_upload_bytes: int = 50 * 1024 * 1024  # 50 MB


def load_settings(env_file: Path | None = None) -> Settings:
    """Load settings, handling the empty-env-var trap explicitly.

    Args:
        env_file: Path to the .env file. Defaults to <project_root>/.env
                  (derived from this file's location, NOT the cwd).

    Raises:
        ConfigurationError: if MISTRAL_API_KEY is missing, empty, or a
            known placeholder value; or if an integer setting is invalid.
    """
    if env_file is None:
        env_file = _DEFAULT_ENV_FILE

    # python-dotenv parses .env correctly (handles export prefix, quotes,
    # inline comments). dotenv_values does NOT touch os.environ, so the
    # empty-var trap in load_dotenv() is avoided entirely.
    file_values: dict[str, str] = {}
    if env_file.is_file():
        parsed = dotenv_values(env_file)
        file_values = {k: v for k, v in parsed.items() if v is not None}

    env = dict(os.environ)

    # --- Mistral API key (required, with trap handling) ---
    api_key = _resolve("MISTRAL_API_KEY", env, file_values)
    if api_key is None:
        raise ConfigurationError(
            "MISTRAL_API_KEY is not set. Provide it via the environment "
            "(e.g. devcontainer remoteEnv) or in the .env file at the "
            f"project root ({env_file}). Get a key from "
            "https://console.mistral.ai/api-keys/"
        )

    # --- Qdrant ---
    qdrant_host = _resolve("QDRANT_HOST", env, file_values, "qdrant")
    qdrant_port = _resolve_int("QDRANT_PORT", env, file_values, 6333, min_value=1, max_value=65535)
    qdrant_collection = _resolve("QDRANT_COLLECTION", env, file_values, "finDoc_rag")

    # --- Model names ---
    ocr_model = _resolve("OCR_MODEL", env, file_values, "mistral-ocr-latest")
    embed_model = _resolve("EMBED_MODEL", env, file_values, "mistral-embed")
    llm_model = _resolve("LLM_MODEL", env, file_values, "mistral-large-latest")

    # --- RAG parameters (range-validated at startup, not request time) ---
    embed_dimension = _resolve_int("EMBED_DIMENSION", env, file_values, 1024, min_value=1)
    top_k = _resolve_int("TOP_K", env, file_values, 5, min_value=1, max_value=100)
    chunk_size = _resolve_int("CHUNK_SIZE", env, file_values, 512, min_value=1)
    chunk_overlap = _resolve_int("CHUNK_OVERLAP", env, file_values, 50, min_value=0)

    if chunk_overlap >= chunk_size:
        raise ConfigurationError(
            f"CHUNK_OVERLAP ({chunk_overlap}) must be < CHUNK_SIZE ({chunk_size})"
        )

    max_upload_bytes = _resolve_int(
        "MAX_UPLOAD_BYTES", env, file_values, 50 * 1024 * 1024, min_value=1
    )

    return Settings(
        mistral_api_key=api_key,
        qdrant_host=qdrant_host,
        qdrant_port=qdrant_port,
        qdrant_collection=qdrant_collection,
        ocr_model=ocr_model,
        embed_model=embed_model,
        llm_model=llm_model,
        embed_dimension=embed_dimension,
        top_k=top_k,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        max_upload_bytes=max_upload_bytes,
    )
