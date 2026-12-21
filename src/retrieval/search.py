"""Dense vector search in Qdrant.

Ticket 03 scope: dense-only search (no hybrid, no reranking — those are
later tickets). The query is embedded with Mistral Embed, then a cosine
similarity search runs against the Qdrant collection.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.api.config import Settings

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from mistralai.client import Mistral
    from qdrant_client import QdrantClient


class RetrievalError(Exception):
    """Raised when the search backend fails."""


class CollectionNotFoundError(RetrievalError):
    """Raised when the Qdrant collection does not exist (no docs ingested)."""


@dataclass(frozen=True)
class RetrievedChunk:
    """A single chunk returned from vector search.

    ``page_number`` is 1-indexed (converted at ingestion time from Mistral
    OCR's 0-indexed ``page.index``).
    """

    doc_id: str
    page_number: int
    chunk_index: int
    text: str
    score: float


async def search(
    query: str,
    settings: Settings,
    mistral_client: Mistral,
    qdrant_client: QdrantClient,
) -> list[RetrievedChunk]:
    """Embed the query and run a dense top-k search in Qdrant.

    Returns chunks ordered by descending similarity score.
    Raises CollectionNotFoundError if the collection does not exist.
    Raises RetrievalError if the embed or search call fails.
    """
    collection = settings.qdrant_collection

    # --- Check collection exists BEFORE embedding (avoids wasting a paid
    # API call when there's nothing to search, and preserves the 404 contract
    # even when the embed service is down) ---
    try:
        if not qdrant_client.collection_exists(collection_name=collection):
            raise CollectionNotFoundError(
                f"Collection {collection!r} does not exist. "
                "Ingest a document via POST /ingest first."
            )
    except CollectionNotFoundError:
        raise
    except Exception as e:
        raise RetrievalError(f"Qdrant collection check failed: {e}") from e

    # --- Embed the query ---
    try:
        embed_response = mistral_client.embeddings.create(
            model=settings.embed_model,
            inputs=[query],
        )
        query_vector = embed_response.data[0].embedding
    except Exception as e:
        raise RetrievalError(f"Mistral Embed failed for query: {e}") from e

    # --- Dense search in Qdrant ---
    try:
        response = qdrant_client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=settings.top_k,
            with_payload=True,
        )
    except Exception as e:
        raise RetrievalError(f"Qdrant search failed: {e}") from e

    # --- Map to RetrievedChunk, ordered by score descending ---
    # Points with missing required payload fields are skipped with a warning
    # rather than fabricating citation data (e.g. defaulting page_number to 1).
    chunks = []
    for point in response.points:
        payload = point.payload or {}
        doc_id = payload.get("doc_id")
        page_number = payload.get("page_number")
        chunk_text = payload.get("chunk_text")
        if not doc_id or page_number is None or not chunk_text:
            logger.warning(
                "Skipping point with incomplete payload: doc_id=%r page_number=%r chunk_text=%r",
                doc_id,
                page_number,
                chunk_text,
            )
            continue
        chunks.append(
            RetrievedChunk(
                doc_id=doc_id,
                page_number=page_number,
                chunk_index=payload.get("chunk_index", 0),
                text=chunk_text,
                score=point.score,
            )
        )

    chunks.sort(key=lambda c: c.score, reverse=True)
    return chunks
