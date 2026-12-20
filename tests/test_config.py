"""Tests for src.api.config — settings loading with the empty-env-var trap.

The trap (ticket 01, documented in handoff): devcontainer remoteEnv sets
MISTRAL_API_KEY to "" when the host shell lacks it. python-dotenv with
override=False will NOT replace an existing-empty variable, so a naive
load_dotenv() leaves the key empty even though .env has a real value.
The config loader must explicitly handle this.
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from src.api.config import ConfigurationError, load_settings


def _clean_env(*keys: str) -> dict[str, str]:
    """Return a copy of os.environ with the given keys removed."""
    return {k: v for k, v in os.environ.items() if k not in keys}


class TestMistralApiKeyResolution:
    """The empty-env-var trap: env var present-but-empty must not mask .env."""

    def test_env_var_set_and_non_empty_wins(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=from_dotenv_file\n")
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "from_env_var"}):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "from_env_var"

    def test_empty_env_var_falls_through_to_dotenv(self, tmp_path):
        """THE TRAP: remoteEnv sets MISTRAL_API_KEY="" — .env must still win."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key_from_dotenv\n")
        with patch.dict(os.environ, {"MISTRAL_API_KEY": ""}):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "real_key_from_dotenv"

    def test_unset_env_var_falls_through_to_dotenv(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key_from_dotenv\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "real_key_from_dotenv"

    def test_whitespace_env_var_falls_through_to_dotenv(self, tmp_path):
        """Whitespace-padded empty env var is treated as unset."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key_from_dotenv\n")
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "   "}):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "real_key_from_dotenv"

    def test_placeholder_env_var_falls_through_to_dotenv(self, tmp_path):
        """Placeholder in env var must not mask a real key in .env."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key_from_dotenv\n")
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "your_api_key_here"}):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "real_key_from_dotenv"

    def test_placeholder_in_dotenv_rejected(self, tmp_path):
        """Placeholder in .env (with no env var) is rejected."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=your_api_key_here\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            with pytest.raises(ConfigurationError, match="MISTRAL_API_KEY"):
                load_settings(env_file=env_file)

    def test_env_var_value_is_stripped(self, tmp_path):
        """Whitespace around env var values is stripped."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=dotenv_key\n")
        with patch.dict(os.environ, {"MISTRAL_API_KEY": "  padded_key  "}):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "padded_key"

    def test_export_prefix_in_dotenv(self, tmp_path):
        """Standard dotenv `export KEY=value` syntax is parsed correctly."""
        env_file = tmp_path / ".env"
        env_file.write_text("export MISTRAL_API_KEY=exported_key\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "exported_key"

    def test_missing_key_everywhere_raises_clear_error(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("# no key here\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            with pytest.raises(ConfigurationError, match="MISTRAL_API_KEY"):
                load_settings(env_file=env_file)

    def test_missing_env_file_and_no_env_var_raises(self, tmp_path):
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            with pytest.raises(ConfigurationError, match="MISTRAL_API_KEY"):
                load_settings(env_file=tmp_path / "nonexistent.env")


class TestIntegerSettings:
    """Integer config values raise ConfigurationError on bad input."""

    def test_non_integer_port_raises_configuration_error(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key\nQDRANT_PORT=abc\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY", "QDRANT_PORT"), clear=True):
            with pytest.raises(ConfigurationError, match="QDRANT_PORT"):
                load_settings(env_file=env_file)

    def test_non_integer_top_k_raises_configuration_error(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key\nTOP_K=not_a_number\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY", "TOP_K"), clear=True):
            with pytest.raises(ConfigurationError, match="TOP_K"):
                load_settings(env_file=env_file)

    def test_valid_integer_port_parsed(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key\nQDRANT_PORT=9333\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY", "QDRANT_PORT"), clear=True):
            s = load_settings(env_file=env_file)
            assert s.qdrant_port == 9333


class TestServiceSettings:
    """Infrastructure settings load from .env with sensible defaults."""

    _INFRA_KEYS = (
        "MISTRAL_API_KEY",
        "QDRANT_HOST",
        "QDRANT_PORT",
        "QDRANT_COLLECTION",
    )

    def test_defaults_when_no_env_file(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key\n")
        with patch.dict(os.environ, _clean_env(*self._INFRA_KEYS), clear=True):
            s = load_settings(env_file=env_file)
            assert s.qdrant_host == "qdrant"
            assert s.qdrant_port == 6333
            assert s.qdrant_collection == "finDoc_rag"

    def test_env_file_overrides_defaults(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text(
            "MISTRAL_API_KEY=real_key\n"
            "QDRANT_HOST=localhost\n"
            "QDRANT_PORT=9333\n"
            "QDRANT_COLLECTION=test_coll\n"
        )
        with patch.dict(os.environ, _clean_env(*self._INFRA_KEYS), clear=True):
            s = load_settings(env_file=env_file)
            assert s.qdrant_host == "localhost"
            assert s.qdrant_port == 9333
            assert s.qdrant_collection == "test_coll"

    def test_model_names_have_defaults(self, tmp_path):
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=real_key\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            s = load_settings(env_file=env_file)
            assert s.ocr_model == "mistral-ocr-latest"
            assert s.embed_model == "mistral-embed"
            assert s.llm_model == "mistral-large-latest"


class TestEnvFileDiscovery:
    """The default .env path is derived from the project root, not cwd."""

    def test_default_env_file_path_is_project_root(self):
        """The module-level default path points at <project_root>/.env."""
        from src.api.config import _DEFAULT_ENV_FILE

        # config.py is at src/api/config.py -> parents[2] is the repo root
        assert _DEFAULT_ENV_FILE.name == ".env"
        assert _DEFAULT_ENV_FILE.parent.name == "finDoc-rag"

    def test_load_settings_with_explicit_env_file(self, tmp_path):
        """load_settings accepts an explicit env_file path (hermetic)."""
        env_file = tmp_path / ".env"
        env_file.write_text("MISTRAL_API_KEY=hermetic_test_key_12345\n")
        with patch.dict(os.environ, _clean_env("MISTRAL_API_KEY"), clear=True):
            s = load_settings(env_file=env_file)
            assert s.mistral_api_key == "hermetic_test_key_12345"
