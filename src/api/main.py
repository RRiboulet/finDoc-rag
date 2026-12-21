"""FastAPI application — FinDoc RAG tracer-bullet API.

Endpoints:
  GET  /health  — liveness probe
  POST /ingest  — PDF upload -> OCR -> chunk -> embed -> Qdrant
  POST /query   — question -> dense search -> Mistral Large -> cited answer

Downstream clients (Mistral, Qdrant) are constructed once at startup and
shared across requests via FastAPI dependency injection. Tests substitute
mocks via ``app.dependency_overrides``. Run with:
  uvicorn src.api.main:app --port 8000
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse
from mistralai.client import Mistral
from qdrant_client import QdrantClient

from src.api.config import ConfigurationError, Settings, load_settings
from src.api.models import (
    HealthResponse,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    SourceCitation,
)
from src.generation.answer import GenerationError, generate_answer
from src.ingestion.pipeline import (
    EmptyDocumentError,
    IngestionError,
    InvalidPDFError,
    ingest_pdf,
)
from src.retrieval.search import (
    CollectionNotFoundError,
    RetrievalError,
    search,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Shared clients (constructed at startup, closed at shutdown)
# ---------------------------------------------------------------------------


class AppState:
    """Holds shared clients for the application lifespan."""

    def __init__(self) -> None:
        self.settings: Settings | None = None
        self.mistral: Mistral | None = None
        self.qdrant: QdrantClient | None = None


state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Construct shared clients at startup; close them at shutdown.

    ConfigurationError at startup is logged but NOT raised — the app starts
    anyway so that requests receive a clear 500 via the exception handler
    rather than the server failing to boot.
    """
    logging.basicConfig(level=logging.INFO)
    logger.info("FinDoc RAG API starting")
    try:
        state.settings = load_settings()
        state.mistral = Mistral(api_key=state.settings.mistral_api_key)
        state.qdrant = QdrantClient(
            host=state.settings.qdrant_host,
            port=state.settings.qdrant_port,
        )
        logger.info(
            "Connected to Qdrant at %s:%d, collection=%s",
            state.settings.qdrant_host,
            state.settings.qdrant_port,
            state.settings.qdrant_collection,
        )
    except ConfigurationError as e:
        logger.error("Startup configuration error: %s", e)
    yield
    logger.info("FinDoc RAG API shutting down")
    if state.qdrant is not None:
        state.qdrant.close()
        state.qdrant = None
    if state.mistral is not None:
        # mistralai SDK v3 client is a context manager; __exit__ closes
        # the underlying HTTP client.
        state.mistral.__exit__(None, None, None)
        state.mistral = None


app = FastAPI(
    title="FinDoc RAG API",
    description="Financial Document Intelligence — tracer-bullet RAG pipeline",
    version="0.1.0",
    lifespan=lifespan,
)


# ---------------------------------------------------------------------------
# Dependency providers (overridable in tests via app.dependency_overrides)
# ---------------------------------------------------------------------------


def get_settings() -> Settings:
    """Return the shared Settings loaded at startup.

    Raises RuntimeError if lifespan has not run — lazy initialization at
    request time is racy under concurrency (FastAPI runs sync dependencies
    in a threadpool). Tests must either run lifespan (via TestClient) or
    override this dependency.
    """
    if state.settings is None:
        raise RuntimeError("Settings not initialized. Lifespan must run before handling requests.")
    return state.settings


def get_mistral_client() -> Mistral:
    """Return the shared Mistral client constructed at startup."""
    if state.mistral is None:
        raise RuntimeError(
            "Mistral client not initialized. Lifespan must run before handling requests."
        )
    return state.mistral


def get_qdrant_client() -> QdrantClient:
    """Return the shared Qdrant client constructed at startup."""
    if state.qdrant is None:
        raise RuntimeError(
            "Qdrant client not initialized. Lifespan must run before handling requests."
        )
    return state.qdrant


# ---------------------------------------------------------------------------
# Exception handler: ConfigurationError -> 500 with clear message
# ---------------------------------------------------------------------------


@app.exception_handler(ConfigurationError)
async def configuration_error_handler(_: object, exc: ConfigurationError) -> JSONResponse:
    # Log the full error server-side (may contain .env paths, etc.)
    logger.error("Configuration error: %s", exc)
    # Return a generic message to the client — don't leak internal details.
    return JSONResponse(
        status_code=500,
        content={"detail": "Server configuration error. Contact the administrator."},
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health() -> HealthResponse:
    """Liveness probe."""
    return HealthResponse(status="ok")


@app.post("/ingest", response_model=IngestResponse, tags=["rag"])
async def ingest(
    file: Annotated[UploadFile, File(description="PDF document to ingest")],
    settings: Annotated[Settings, Depends(get_settings)],
    mistral_client: Annotated[Mistral, Depends(get_mistral_client)],
    qdrant_client: Annotated[QdrantClient, Depends(get_qdrant_client)],
) -> IngestResponse:
    """Ingest a PDF: OCR -> chunk -> embed -> store in Qdrant.

    Returns doc_id and chunks_created on success.
    """
    pdf_bytes = await file.read()
    filename = file.filename or "unknown.pdf"

    if len(pdf_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=(
                f"File too large: {len(pdf_bytes)} bytes exceeds "
                f"limit of {settings.max_upload_bytes} bytes."
            ),
        )

    try:
        result = await ingest_pdf(
            pdf_bytes=pdf_bytes,
            filename=filename,
            settings=settings,
            mistral_client=mistral_client,
            qdrant_client=qdrant_client,
        )
    except InvalidPDFError as e:
        # Client error — safe to return the detail (it's about their file).
        raise HTTPException(status_code=400, detail=str(e)) from e
    except EmptyDocumentError as e:
        # Client error — safe to return the detail.
        raise HTTPException(status_code=422, detail=str(e)) from e
    except IngestionError as e:
        # Upstream failure — log details server-side, return generic message.
        logger.error("Ingestion failed for %s: %s", filename, e)
        raise HTTPException(
            status_code=502,
            detail="Upstream service error during ingestion. Please try again later.",
        ) from e

    logger.info(
        "Ingested %s: doc_id=%s, chunks=%d",
        filename,
        result.doc_id,
        result.chunks_created,
    )
    return IngestResponse(
        doc_id=result.doc_id,
        chunks_created=result.chunks_created,
        filename=result.filename,
    )


@app.post("/query", response_model=QueryResponse, tags=["rag"])
async def query(
    request: QueryRequest,
    settings: Annotated[Settings, Depends(get_settings)],
    mistral_client: Annotated[Mistral, Depends(get_mistral_client)],
    qdrant_client: Annotated[QdrantClient, Depends(get_qdrant_client)],
) -> QueryResponse:
    """Answer a question using dense search + Mistral Large.

    Returns the generated answer with source citations.
    """
    try:
        chunks = await search(
            query=request.query,
            settings=settings,
            mistral_client=mistral_client,
            qdrant_client=qdrant_client,
        )
    except CollectionNotFoundError as e:
        # Client error — safe to return the detail.
        raise HTTPException(status_code=404, detail=str(e)) from e
    except RetrievalError as e:
        # Upstream failure — log details server-side, return generic message.
        logger.error("Retrieval failed: %s", e)
        raise HTTPException(
            status_code=502,
            detail="Upstream service error during retrieval. Please try again later.",
        ) from e

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail=("No relevant documents found. Ingest a document via POST /ingest first."),
        )

    try:
        result = await generate_answer(
            query=request.query,
            chunks=chunks,
            settings=settings,
            mistral_client=mistral_client,
        )
    except GenerationError as e:
        # Upstream failure — log details server-side, return generic message.
        logger.error("Generation failed: %s", e)
        raise HTTPException(
            status_code=502,
            detail="Upstream service error during generation. Please try again later.",
        ) from e

    return QueryResponse(
        answer=result.answer,
        sources=[
            SourceCitation(
                doc_id=s.doc_id,
                page_number=s.page_number,
                snippet=s.snippet,
                score=s.score,
            )
            for s in result.sources
        ],
    )
