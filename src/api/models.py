"""Pydantic request/response models for the FinDoc RAG API."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class QueryRequest(BaseModel):
    """Request body for POST /query."""

    query: str = Field(
        ...,
        min_length=1,
        max_length=4096,
        description="Natural language question",
    )

    @field_validator("query")
    @classmethod
    def strip_and_validate_query(cls, v: str) -> str:
        """Strip whitespace and reject empty-after-strip queries."""
        stripped = v.strip()
        if not stripped:
            raise ValueError("Query must not be empty or whitespace-only.")
        return stripped


class SourceCitation(BaseModel):
    """A single source citation in a query response.

    ``page_number`` is 1-indexed (human-facing).
    """

    doc_id: str
    page_number: int
    snippet: str
    score: float


class QueryResponse(BaseModel):
    """Response body for POST /query."""

    answer: str
    sources: list[SourceCitation]


class IngestResponse(BaseModel):
    """Response body for POST /ingest."""

    doc_id: str
    chunks_created: int
    filename: str


class HealthResponse(BaseModel):
    """Response body for GET /health."""

    status: str
