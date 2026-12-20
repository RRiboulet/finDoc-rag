"""Ingestion pipeline: PDF -> Mistral OCR -> LlamaIndex chunks -> Mistral Embed -> Qdrant.

The pipeline is dependency-injected (Mistral + Qdrant clients are passed in)
so unit tests can mock external services. The FastAPI layer constructs real
clients and calls ``ingest_pdf``.

Page numbers are stored 1-indexed (human-facing) — Mistral OCR returns
0-indexed ``page.index``, which is converted at ingestion time.
"""

from __future__ import annotations

import base64
import io
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING

from llama_index.core.node_parser import SentenceSplitter
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from qdrant_client.models import Distance, PointStruct, VectorParams

from src.api.config import Settings

if TYPE_CHECKING:
    from mistralai.client import Mistral
    from qdrant_client import QdrantClient

# PDF magic bytes
_PDF_MAGIC = b"%PDF-"

# doc_id length: 12 hex chars = 48 bits, collision probability negligible
# for a tracer-bullet MVP (birthday bound ~16M docs for 50% collision).
_DOC_ID_LENGTH = 12


class InvalidPDFError(Exception):
    """Raised when uploaded bytes are not a valid, parseable PDF."""


class IngestionError(Exception):
    """Raised when an upstream service (OCR, embed, Qdrant) fails."""


class EmptyDocumentError(Exception):
    """Raised when a valid PDF yields no extractable text (e.g. image-only)."""


@dataclass(frozen=True)
class IngestResult:
    """Result of a successful ingestion."""

    doc_id: str
    chunks_created: int
    filename: str


def _validate_pdf(pdf_bytes: bytes) -> None:
    """Validate magic bytes AND parseability. Raises InvalidPDFError."""
    if not pdf_bytes:
        raise InvalidPDFError("Empty file: no bytes received.")
    if not pdf_bytes.startswith(_PDF_MAGIC):
        raise InvalidPDFError(
            "File is not a valid PDF (missing %PDF- magic bytes). Only PDF documents are supported."
        )
    # Magic bytes alone are insufficient — a truncated/corrupt PDF that
    # starts with %PDF- would fail later inside Mistral OCR with a 502.
    # Parse with pypdf to catch structural corruption up front -> 400.
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        _ = len(reader.pages)  # Force page tree parsing
    except (PdfReadError, Exception) as e:
        raise InvalidPDFError(f"File has PDF magic bytes but is corrupt or unparseable: {e}") from e


def _chunk_page(text: str, splitter: SentenceSplitter) -> list[str]:
    """Split a page's markdown text into chunk strings."""
    if not text or not text.strip():
        return []
    return [c for c in splitter.split_text(text) if c.strip()]


async def ingest_pdf(
    pdf_bytes: bytes,
    filename: str,
    settings: Settings,
    mistral_client: Mistral,
    qdrant_client: QdrantClient,
) -> IngestResult:
    """Run the full ingestion pipeline for a single PDF.

    Steps:
      1. Validate PDF magic bytes AND parseability (pypdf).
      2. Generate a doc_id.
      3. Mistral OCR -> per-page markdown.
      4. LlamaIndex SentenceSplitter -> text chunks with page metadata.
      5. Mistral Embed -> vector per chunk (aligned by response index).
      6. Qdrant upsert (creating the collection if needed; TOCTOU-safe).

    Returns:
        IngestResult with doc_id and chunks_created.

    Raises:
        InvalidPDFError: bytes are not a valid, parseable PDF.
        EmptyDocumentError: valid PDF but no extractable text.
        IngestionError: an upstream service call failed.
    """
    _validate_pdf(pdf_bytes)
    doc_id = uuid.uuid4().hex[:_DOC_ID_LENGTH]

    # --- Step 1: Mistral OCR ---
    b64_pdf = base64.b64encode(pdf_bytes).decode("ascii")
    data_url = f"data:application/pdf;base64,{b64_pdf}"
    try:
        ocr_response = mistral_client.ocr.process(
            model=settings.ocr_model,
            document={
                "type": "document_url",
                "document_url": data_url,
                "document_name": filename,
            },
        )
    except Exception as e:
        raise IngestionError(f"Mistral OCR failed: {e}") from e

    # --- Step 2: Chunk each page with LlamaIndex ---
    try:
        splitter = SentenceSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
    except Exception as e:
        raise IngestionError(
            f"Invalid chunking config (chunk_size={settings.chunk_size}, "
            f"chunk_overlap={settings.chunk_overlap}): {e}"
        ) from e

    # List of (page_number_1_indexed, chunk_text, chunk_index_within_page)
    chunks: list[tuple[int, str, int]] = []
    pages = getattr(ocr_response, "pages", None) or []
    for page in pages:
        page_markdown = getattr(page, "markdown", None) or ""
        # Mistral OCR page.index is 0-based; store 1-indexed for humans.
        page_num = (getattr(page, "index", 0) or 0) + 1
        page_chunks = _chunk_page(page_markdown, splitter)
        for ci, text in enumerate(page_chunks):
            chunks.append((page_num, text, ci))

    if not chunks:
        raise EmptyDocumentError(
            "OCR returned no extractable text. The PDF may be image-only "
            "(scanned without a text layer) or the pages are blank."
        )

    # --- Step 3: Embed all chunks in one batch ---
    texts = [c[1] for c in chunks]
    try:
        embed_response = mistral_client.embeddings.create(
            model=settings.embed_model,
            inputs=texts,
        )
    except Exception as e:
        raise IngestionError(f"Mistral Embed failed: {e}") from e

    # Align vectors to chunks by response index (not positional zip) to
    # guard against out-of-order API responses.
    data = getattr(embed_response, "data", None) or []
    if len(data) != len(chunks):
        raise IngestionError(
            f"Embedding count mismatch: {len(data)} vectors for {len(chunks)} chunks."
        )
    # Build index -> embedding map, then order by chunk position.
    embedding_by_index: dict[int, list[float]] = {}
    for i, d in enumerate(data):
        idx = getattr(d, "index", i)
        emb = getattr(d, "embedding", None)
        if emb is not None:
            embedding_by_index[idx] = emb
    try:
        embeddings = [embedding_by_index[i] for i in range(len(chunks))]
    except KeyError as e:
        raise IngestionError(f"Embedding response missing index {e}; cannot align vectors.") from e

    # --- Step 4: Ensure Qdrant collection exists (TOCTOU-safe) ---
    collection = settings.qdrant_collection
    try:
        if not qdrant_client.collection_exists(collection_name=collection):
            try:
                qdrant_client.create_collection(
                    collection_name=collection,
                    vectors_config=VectorParams(
                        size=settings.embed_dimension,
                        distance=Distance.COSINE,
                    ),
                )
            except Exception as e:
                # TOCTOU: another concurrent request may have created the
                # collection between our exists() check and create() call.
                # Re-check; if it now exists, proceed. Otherwise re-raise.
                if not qdrant_client.collection_exists(collection_name=collection):
                    raise IngestionError(f"Qdrant collection creation failed: {e}") from e
    except IngestionError:
        raise
    except Exception as e:
        raise IngestionError(f"Qdrant collection setup failed: {e}") from e

    # --- Step 5: Upsert points ---
    points = []
    for i, ((page_num, text, chunk_idx), vector) in enumerate(zip(chunks, embeddings)):
        points.append(
            PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc_id}:{i}")),
                vector=vector,
                payload={
                    "doc_id": doc_id,
                    "page_number": page_num,
                    "chunk_index": chunk_idx,
                    "chunk_text": text,
                    "filename": filename,
                },
            )
        )

    try:
        qdrant_client.upsert(
            collection_name=collection,
            points=points,
        )
    except Exception as e:
        raise IngestionError(f"Qdrant upsert failed: {e}") from e

    return IngestResult(
        doc_id=doc_id,
        chunks_created=len(chunks),
        filename=filename,
    )
