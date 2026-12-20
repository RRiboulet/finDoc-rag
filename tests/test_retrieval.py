"""Tests for src.retrieval.search — dense vector search in Qdrant."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.retrieval.search import (
    CollectionNotFoundError,
    RetrievalError,
    RetrievedChunk,
    search,
)


def _make_mock_mistral(query_embedding: list[float]) -> MagicMock:
    client = MagicMock()
    resp = MagicMock()
    d = MagicMock()
    d.embedding = query_embedding
    resp.data = [d]
    client.embeddings.create.return_value = resp
    return client


def _make_mock_qdrant(
    results: list[tuple[float, dict]], collection_exists: bool = True
) -> MagicMock:
    client = MagicMock()
    client.collection_exists.return_value = collection_exists
    scored = []
    for score, payload in results:
        p = MagicMock()
        p.score = score
        p.payload = payload
        scored.append(p)
    client.query_points.return_value = MagicMock(points=scored)
    return client


class TestDenseSearch:
    async def test_returns_retrieved_chunks_with_metadata(self, settings):
        mock_mistral = _make_mock_mistral([0.1] * 1024)
        mock_qdrant = _make_mock_qdrant(
            [
                (
                    0.95,
                    {
                        "doc_id": "abc123",
                        "page_number": 1,
                        "chunk_text": "Total: $1,500.00",
                        "chunk_index": 0,
                    },
                ),
                (
                    0.87,
                    {
                        "doc_id": "abc123",
                        "page_number": 2,
                        "chunk_text": "Vendor: Acme Corp",
                        "chunk_index": 0,
                    },
                ),
            ]
        )
        results = await search(
            query="What is the total?",
            settings=settings,
            mistral_client=mock_mistral,
            qdrant_client=mock_qdrant,
        )
        assert len(results) == 2
        assert all(isinstance(r, RetrievedChunk) for r in results)
        assert results[0].doc_id == "abc123"
        assert results[0].page_number == 1
        assert results[0].text == "Total: $1,500.00"
        assert results[0].score == 0.95

    async def test_query_is_embedded_before_search(self, settings):
        mock_mistral = _make_mock_mistral([0.2] * 1024)
        mock_qdrant = _make_mock_qdrant([])
        await search(
            query="total amount",
            settings=settings,
            mistral_client=mock_mistral,
            qdrant_client=mock_qdrant,
        )
        mock_mistral.embeddings.create.assert_called_once()
        call_kwargs = mock_mistral.embeddings.create.call_args.kwargs
        assert call_kwargs["inputs"] == ["total amount"]

    async def test_qdrant_searched_with_query_vector(self, settings):
        query_emb = [0.3] * 1024
        mock_mistral = _make_mock_mistral(query_emb)
        mock_qdrant = _make_mock_qdrant([])
        await search(
            query="test",
            settings=settings,
            mistral_client=mock_mistral,
            qdrant_client=mock_qdrant,
        )
        mock_qdrant.query_points.assert_called_once()
        call_kwargs = mock_qdrant.query_points.call_args.kwargs
        assert call_kwargs["collection_name"] == settings.qdrant_collection
        assert call_kwargs["query"] == query_emb
        assert call_kwargs["limit"] == settings.top_k

    async def test_empty_results_returned_as_empty_list(self, settings):
        mock_mistral = _make_mock_mistral([0.1] * 1024)
        mock_qdrant = _make_mock_qdrant([])
        results = await search(
            query="nonexistent",
            settings=settings,
            mistral_client=mock_mistral,
            qdrant_client=mock_qdrant,
        )
        assert results == []

    async def test_collection_not_found_raises_specific_error(self, settings):
        """Query before any ingest -> CollectionNotFoundError (maps to 404)."""
        mock_mistral = _make_mock_mistral([0.1] * 1024)
        mock_qdrant = _make_mock_qdrant([], collection_exists=False)
        with pytest.raises(CollectionNotFoundError, match="does not exist"):
            await search(
                query="test",
                settings=settings,
                mistral_client=mock_mistral,
                qdrant_client=mock_qdrant,
            )

    async def test_qdrant_error_wrapped_as_retrieval_error(self, settings):
        mock_mistral = _make_mock_mistral([0.1] * 1024)
        mock_qdrant = MagicMock()
        mock_qdrant.collection_exists.return_value = True
        mock_qdrant.query_points.side_effect = Exception("connection refused")
        with pytest.raises(RetrievalError, match="Qdrant"):
            await search(
                query="test",
                settings=settings,
                mistral_client=mock_mistral,
                qdrant_client=mock_qdrant,
            )

    async def test_results_ordered_by_score_descending(self, settings):
        mock_mistral = _make_mock_mistral([0.1] * 1024)
        mock_qdrant = _make_mock_qdrant(
            [
                (0.70, {"doc_id": "d", "page_number": 1, "chunk_text": "c", "chunk_index": 0}),
                (0.99, {"doc_id": "a", "page_number": 1, "chunk_text": "c", "chunk_index": 0}),
                (0.85, {"doc_id": "b", "page_number": 1, "chunk_text": "c", "chunk_index": 0}),
            ]
        )
        results = await search(
            query="test",
            settings=settings,
            mistral_client=mock_mistral,
            qdrant_client=mock_qdrant,
        )
        scores = [r.score for r in results]
        assert scores == sorted(scores, reverse=True)
