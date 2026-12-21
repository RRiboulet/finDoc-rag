"""Shared pytest fixtures for the FinDoc RAG test suite.

All fixtures are hermetic — no real .env files, network calls, or external
services are touched. API tests patch module-level dependencies in
``src.api.main`` so that lifespan runs with mocks.
"""

from __future__ import annotations

import io
from unittest.mock import MagicMock

import pytest
from pypdf import PdfWriter

from src.api.config import Settings


def make_minimal_pdf() -> bytes:
    """Create a minimal but structurally valid PDF using pypdf.

    Public (no underscore) so test modules can import it without breaking
    encapsulation. Generates a real minimal PDF that passes both magic-byte
    and structural checks.
    """
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture
def valid_pdf_bytes() -> bytes:
    """A minimal, structurally valid PDF for testing."""
    return make_minimal_pdf()


@pytest.fixture
def settings() -> Settings:
    """A Settings instance with a dummy API key for unit tests."""
    return Settings(mistral_api_key="test-key-for-unit-tests")


def _build_mock_mistral() -> MagicMock:
    """Build a mock Mistral client with canned OCR, embedding, and chat responses."""
    client = MagicMock()

    # OCR: single page with invoice-like markdown
    ocr_resp = MagicMock()
    page = MagicMock()
    page.index = 0  # Mistral OCR is 0-indexed
    page.markdown = "# Invoice INV-001\n\nTotal: $1,500.00\nVendor: Acme Corp"
    ocr_resp.pages = [page]
    client.ocr.process.return_value = ocr_resp

    # Embeddings: return a 1024-dim vector per input
    def _embed_side_effect(*, model, inputs, **kwargs):
        resp = MagicMock()
        resp.data = []
        for i, _ in enumerate(inputs):
            d = MagicMock()
            d.embedding = [0.1 * (i + 1)] * 1024
            d.index = i
            resp.data.append(d)
        return resp

    client.embeddings.create.side_effect = _embed_side_effect

    # Chat: return a simple string content
    chat_resp = MagicMock()
    choice = MagicMock()
    msg = MagicMock()
    msg.content = "The total is $1,500.00."
    choice.message = msg
    chat_resp.choices = [choice]
    client.chat.complete.return_value = chat_resp

    return client


@pytest.fixture
def mock_mistral() -> MagicMock:
    """A mock Mistral client with canned OCR, embedding, and chat responses."""
    return _build_mock_mistral()


def _build_mock_qdrant() -> MagicMock:
    """Build a mock Qdrant client with collection_exists=True and one search result."""
    client = MagicMock()
    client.collection_exists.return_value = True

    point = MagicMock()
    point.score = 0.95
    point.payload = {
        "doc_id": "abc123",
        "page_number": 1,  # 1-indexed
        "chunk_index": 0,
        "chunk_text": "Total: $1,500.00",
        "filename": "invoice.pdf",
    }
    client.query_points.return_value = MagicMock(points=[point])
    return client


@pytest.fixture
def mock_qdrant() -> MagicMock:
    """A mock Qdrant client with collection_exists=True and one search result."""
    return _build_mock_qdrant()


@pytest.fixture
def hermetic_api(monkeypatch):
    """Patch module-level dependencies in src.api.main so that TestClient
    lifespan runs entirely with mocks — no real .env, no real network.

    Yields a dict with the mock objects so tests can customize behavior.
    """
    from src.api import main as main_module

    test_settings = Settings(mistral_api_key="hermetic-test-key")
    mock_mistral = _build_mock_mistral()
    mock_qdrant = _build_mock_qdrant()

    monkeypatch.setattr(main_module, "load_settings", lambda: test_settings)
    monkeypatch.setattr(main_module, "Mistral", lambda **kwargs: mock_mistral)
    monkeypatch.setattr(main_module, "QdrantClient", lambda **kwargs: mock_qdrant)

    return {
        "settings": test_settings,
        "mistral": mock_mistral,
        "qdrant": mock_qdrant,
    }
