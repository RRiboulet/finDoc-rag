"""Answer generation with Mistral Large, grounded in retrieved chunks.

Ticket 03 scope: simple cited answers. The LLM receives the retrieved
chunks as context and is instructed to cite sources. Sources are returned
alongside the answer with doc_id, page_number (1-indexed), and a text
snippet.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from src.api.config import Settings
from src.retrieval.search import RetrievedChunk

if TYPE_CHECKING:
    from mistralai.client import Mistral

# Max characters for a source snippet in the API response.
_SNIPPET_MAX_CHARS = 300

_SYSTEM_PROMPT = """You are a precise financial document assistant. Answer the \
user's question using ONLY the provided context excerpts. Rules:
- Cite your sources inline using [doc_id page N] notation after each claim.
- If the context does not contain the answer, say "I don't find this \
information in the provided documents."
- Be concise and factual. Do not invent numbers, dates, or names.
- For financial figures, quote the exact amount as it appears in the context.
"""


class GenerationError(Exception):
    """Raised when answer generation fails."""


@dataclass(frozen=True)
class SourceCitation:
    """A single source citation."""

    doc_id: str
    page_number: int
    snippet: str
    score: float


@dataclass(frozen=True)
class QueryAnswer:
    """A generated answer with its source citations."""

    answer: str
    sources: list[SourceCitation]


def _extract_text_content(content: object) -> str:
    """Extract plain text from a Mistral chat message content.

    The mistralai SDK v3 returns ``message.content`` as either a plain str
    or a list of content-part objects (e.g. ThinkChunk, TextChunk). This
    normalizes both forms to a single string.

    Returns ""
    for None or unrecognised content — the caller treats empty as an error.
    """
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
                continue
            text = getattr(part, "text", None)
            if text is not None:
                parts.append(str(text))
            elif isinstance(part, dict) and "text" in part:
                parts.append(str(part["text"]))
        return "".join(parts)
    return str(content)


def _build_context(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks as numbered context blocks for the LLM."""
    parts = []
    for i, chunk in enumerate(chunks, start=1):
        parts.append(
            f"[Context {i}] (doc_id={chunk.doc_id}, page={chunk.page_number})\n{chunk.text}"
        )
    return "\n\n".join(parts)


def _make_source(chunk: RetrievedChunk) -> SourceCitation:
    """Build a source citation from a retrieved chunk."""
    if len(chunk.text) > _SNIPPET_MAX_CHARS:
        snippet = chunk.text[: _SNIPPET_MAX_CHARS - 3] + "..."
    else:
        snippet = chunk.text
    return SourceCitation(
        doc_id=chunk.doc_id,
        page_number=chunk.page_number,
        snippet=snippet,
        score=round(chunk.score, 4),
    )


async def generate_answer(
    query: str,
    chunks: list[RetrievedChunk],
    settings: Settings,
    mistral_client: Mistral,
) -> QueryAnswer:
    """Generate a cited answer from retrieved chunks via Mistral Large.

    Raises GenerationError if chunks is empty, the LLM call fails, or the
    LLM returns empty content.
    """
    if not chunks:
        raise GenerationError(
            "No relevant context found for this query. "
            "Ingest a document first, or try a different question."
        )

    context = _build_context(chunks)
    user_message = (
        f"Context excerpts:\n\n{context}\n\n"
        f"Question: {query}\n\n"
        "Answer the question using only the context above. Cite sources."
    )

    try:
        response = mistral_client.chat.complete(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.1,
        )
        raw_content = response.choices[0].message.content
        answer_text = _extract_text_content(raw_content)
    except Exception as e:
        raise GenerationError(f"Mistral Large generation failed: {e}") from e

    if not answer_text.strip():
        raise GenerationError(
            "Mistral Large returned an empty response. The request may have been content-filtered."
        )

    sources = [_make_source(c) for c in chunks]
    return QueryAnswer(answer=answer_text, sources=sources)
