"""Tests for src.api.main — FastAPI endpoints with mocked downstream services.

All tests are hermetic: the ``hermetic_api`` fixture patches module-level
dependencies in ``src.api.main`` so that TestClient lifespan runs with mocks.
No real .env files, network calls, or external services are touched.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.config import ConfigurationError, Settings
from src.api.main import app, get_settings
from tests.conftest import make_minimal_pdf

VALID_PDF = make_minimal_pdf()


@pytest.fixture
def client(hermetic_api):
    """TestClient running lifespan with fully mocked dependencies."""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


class TestHealthEndpoint:
    def test_health_returns_200(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestIngestEndpoint:
    def test_ingest_returns_200_with_doc_id_and_chunks(self, client):
        response = client.post(
            "/ingest",
            files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
        )
        assert response.status_code == 200
        data = response.json()
        assert "doc_id" in data
        assert "chunks_created" in data
        assert data["chunks_created"] >= 1
        assert isinstance(data["doc_id"], str)
        assert len(data["doc_id"]) > 0

    def test_ingest_invalid_pdf_returns_400(self, client):
        response = client.post(
            "/ingest",
            files={"file": ("notpdf.txt", b"not a pdf", "text/plain")},
        )
        assert response.status_code == 400
        assert "PDF" in response.json()["detail"]

    def test_ingest_empty_file_returns_400(self, client):
        response = client.post(
            "/ingest",
            files={"file": ("empty.pdf", b"", "application/pdf")},
        )
        assert response.status_code == 400

    def test_ingest_no_file_returns_422(self, client):
        response = client.post("/ingest")
        assert response.status_code == 422

    def test_ingest_upstream_error_returns_502_generic_message(self, client, hermetic_api):
        """502 responses must not leak internal error details to clients."""
        hermetic_api["mistral"].ocr.process.side_effect = Exception(
            "Internal host: qdrant.prod.corp token=secret123"
        )
        response = client.post(
            "/ingest",
            files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
        )
        assert response.status_code == 502
        detail = response.json()["detail"]
        # Must NOT contain the internal error message
        assert "qdrant.prod.corp" not in detail
        assert "secret123" not in detail
        assert "Internal host" not in detail

    def test_ingest_empty_document_returns_422(self, client, hermetic_api):
        """Image-only PDF (no text layer) -> 422, not 502."""
        ocr_resp = MagicMock()
        page = MagicMock()
        page.index = 0
        page.markdown = ""
        ocr_resp.pages = [page]
        hermetic_api["mistral"].ocr.process.return_value = ocr_resp
        response = client.post(
            "/ingest",
            files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
        )
        assert response.status_code == 422
        assert "no extractable text" in response.json()["detail"].lower()

    def test_ingest_oversized_upload_returns_413(self, client, hermetic_api):
        """Uploads exceeding max_upload_bytes are rejected with 413."""
        hermetic_api["settings"] = Settings(mistral_api_key="test", max_upload_bytes=100)
        # Re-patch load_settings to return the small-limit settings
        from src.api import main as main_module

        main_module.state.settings = hermetic_api["settings"]

        big_pdf = VALID_PDF + b"\x00" * 200  # > 100 bytes
        response = client.post(
            "/ingest",
            files={"file": ("big.pdf", big_pdf, "application/pdf")},
        )
        assert response.status_code == 413
        assert "too large" in response.json()["detail"].lower()


class TestQueryEndpoint:
    def test_query_returns_200_with_answer_and_sources(self, client):
        response = client.post(
            "/query",
            json={"query": "What is the total amount?"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "answer" in data
        assert "sources" in data
        assert isinstance(data["answer"], str)
        assert len(data["answer"]) > 0
        assert isinstance(data["sources"], list)
        assert len(data["sources"]) >= 1

    def test_query_sources_have_required_fields(self, client):
        response = client.post(
            "/query",
            json={"query": "What is the total?"},
        )
        data = response.json()
        for src in data["sources"]:
            assert "doc_id" in src
            assert "page_number" in src
            assert "snippet" in src

    def test_query_empty_string_returns_422(self, client):
        response = client.post("/query", json={"query": ""})
        assert response.status_code == 422

    def test_query_whitespace_only_returns_422(self, client):
        """Whitespace-only queries are rejected after stripping."""
        response = client.post("/query", json={"query": "   "})
        assert response.status_code == 422

    def test_query_too_long_returns_422(self, client):
        """Queries exceeding max_length are rejected."""
        response = client.post("/query", json={"query": "x" * 5000})
        assert response.status_code == 422

    def test_query_missing_field_returns_422(self, client):
        response = client.post("/query", json={})
        assert response.status_code == 422

    def test_query_no_collection_returns_404(self, client, hermetic_api):
        """Query before any ingest -> 404 (collection does not exist)."""
        hermetic_api["qdrant"].collection_exists.return_value = False
        response = client.post("/query", json={"query": "nonexistent"})
        assert response.status_code == 404
        assert "does not exist" in response.json()["detail"].lower()

    def test_query_no_results_returns_404(self, client, hermetic_api):
        """Collection exists but returns zero points -> 404."""
        hermetic_api["qdrant"].query_points.return_value = MagicMock(points=[])
        response = client.post("/query", json={"query": "nonexistent"})
        assert response.status_code == 404

    def test_query_upstream_error_returns_502_generic_message(self, client, hermetic_api):
        """502 responses must not leak internal error details."""
        hermetic_api["mistral"].chat.complete.side_effect = Exception(
            "rate limited by upstream prod-api.internal.corp"
        )
        response = client.post("/query", json={"query": "test"})
        assert response.status_code == 502
        detail = response.json()["detail"]
        assert "prod-api.internal.corp" not in detail
        assert "rate limited" not in detail

    def test_query_collection_check_before_embed(self, client, hermetic_api):
        """When collection doesn't exist, 404 is returned even if embed would fail.

        This verifies the collection check runs BEFORE the embed call,
        preserving the 404 contract and avoiding wasted API calls.
        """
        hermetic_api["qdrant"].collection_exists.return_value = False
        hermetic_api["mistral"].embeddings.create.side_effect = Exception("embed service down")
        response = client.post("/query", json={"query": "test"})
        # Should be 404 (collection not found), not 502 (embed failed)
        assert response.status_code == 404
        # Embed should NOT have been called
        hermetic_api["mistral"].embeddings.create.assert_not_called()


class TestMissingApiKey:
    def test_missing_key_returns_500_generic_message(self, hermetic_api):
        """When settings can't load, endpoints return 500 with a generic message.

        The detailed error is logged server-side but not leaked to clients.
        """

        def _raise_config_error():
            raise ConfigurationError(
                "MISTRAL_API_KEY is not set. Provide it via the environment "
                "or in the .env file at the project root."
            )

        app.dependency_overrides[get_settings] = _raise_config_error
        try:
            with TestClient(app, raise_server_exceptions=False) as c:
                response = c.post(
                    "/ingest",
                    files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
                )
                assert response.status_code == 500
                detail = response.json()["detail"]
                # Generic message — must NOT leak the internal detail
                assert "MISTRAL_API_KEY" not in detail
                assert ".env" not in detail
                assert "configuration" in detail.lower()
        finally:
            app.dependency_overrides.clear()


class TestUninitializedState:
    """Endpoints called without lifespan raise a clear error, not a silent
    lazy-init that races under concurrency."""

    def test_get_settings_without_lifespan_raises(self):
        from src.api.main import state

        original = state.settings
        state.settings = None
        try:
            with pytest.raises(RuntimeError, match="not initialized"):
                get_settings()
        finally:
            state.settings = original

    def test_get_mistral_client_without_lifespan_raises(self):
        from src.api.main import get_mistral_client, state

        original = state.mistral
        state.mistral = None
        try:
            with pytest.raises(RuntimeError, match="not initialized"):
                get_mistral_client()
        finally:
            state.mistral = original

    def test_get_qdrant_client_without_lifespan_raises(self):
        from src.api.main import get_qdrant_client, state

        original = state.qdrant
        state.qdrant = None
        try:
            with pytest.raises(RuntimeError, match="not initialized"):
                get_qdrant_client()
        finally:
            state.qdrant = original
