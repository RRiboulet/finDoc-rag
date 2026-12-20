"""Tests for src.api.main — FastAPI endpoints with mocked downstream services.

Uses FastAPI TestClient + dependency_overrides to inject mock Mistral/Qdrant
clients. Live E2E validation against real services was performed manually
(see ticket 03 doc for results).
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.config import ConfigurationError, Settings
from src.api.main import (
    app,
    get_mistral_client,
    get_qdrant_client,
    get_settings,
)
from tests.conftest import _make_minimal_pdf

VALID_PDF = _make_minimal_pdf()


def _make_settings() -> Settings:
    return Settings(mistral_api_key="test-key")


@pytest.fixture
def client(mock_mistral, mock_qdrant):
    """TestClient with mocked settings + Mistral + Qdrant via DI overrides."""
    test_settings = _make_settings()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_mistral_client] = lambda: mock_mistral
    app.dependency_overrides[get_qdrant_client] = lambda: mock_qdrant
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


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

    def test_ingest_upstream_error_returns_502(self, client, mock_mistral):
        mock_mistral.ocr.process.side_effect = Exception("API down")
        response = client.post(
            "/ingest",
            files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
        )
        assert response.status_code == 502

    def test_ingest_empty_document_returns_422(self, client, mock_mistral):
        """Image-only PDF (no text layer) -> 422, not 502."""
        ocr_resp = MagicMock()
        page = MagicMock()
        page.index = 0
        page.markdown = ""
        ocr_resp.pages = [page]
        mock_mistral.ocr.process.return_value = ocr_resp
        response = client.post(
            "/ingest",
            files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
        )
        assert response.status_code == 422
        assert "no extractable text" in response.json()["detail"].lower()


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

    def test_query_missing_field_returns_422(self, client):
        response = client.post("/query", json={})
        assert response.status_code == 422

    def test_query_no_collection_returns_404(self, client, mock_qdrant):
        """Query before any ingest -> 404 (collection does not exist)."""
        mock_qdrant.collection_exists.return_value = False
        response = client.post("/query", json={"query": "nonexistent"})
        assert response.status_code == 404
        assert "does not exist" in response.json()["detail"].lower()

    def test_query_no_results_returns_404(self, client, mock_qdrant):
        """Collection exists but returns zero points -> 404."""
        mock_qdrant.query_points.return_value = MagicMock(points=[])
        response = client.post("/query", json={"query": "nonexistent"})
        assert response.status_code == 404

    def test_query_upstream_error_returns_502(self, client, mock_mistral):
        mock_mistral.chat.complete.side_effect = Exception("rate limited")
        response = client.post("/query", json={"query": "test"})
        assert response.status_code == 502


class TestMissingApiKey:
    def test_missing_key_returns_500_with_clear_message(self):
        """When settings can't load (no API key), endpoints return 500."""

        def _raise_config_error():
            raise ConfigurationError(
                "MISTRAL_API_KEY is not set. Provide it via the environment "
                "or in the .env file at the project root."
            )

        app.dependency_overrides[get_settings] = _raise_config_error
        with TestClient(app, raise_server_exceptions=False) as c:
            response = c.post(
                "/ingest",
                files={"file": ("invoice.pdf", VALID_PDF, "application/pdf")},
            )
            assert response.status_code == 500
            assert "MISTRAL_API_KEY" in response.json()["detail"]
        app.dependency_overrides.clear()
