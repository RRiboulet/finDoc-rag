"""Tests for src.generation.answer — Mistral Large generation with citations."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from src.generation.answer import (
    GenerationError,
    QueryAnswer,
    SourceCitation,
    _extract_text_content,
    generate_answer,
)
from src.retrieval.search import RetrievedChunk


def _make_chunks() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            doc_id="abc123",
            page_number=1,
            chunk_index=0,
            text="Invoice INV-2024-001. Total amount: $1,500.00. Vendor: Acme Corp.",
            score=0.95,
        ),
        RetrievedChunk(
            doc_id="abc123",
            page_number=2,
            chunk_index=0,
            text="Line items: 10x Widget A @ $100, 5x Widget B @ $100.",
            score=0.87,
        ),
    ]


def _make_mock_mistral(answer_text: str) -> MagicMock:
    client = MagicMock()
    resp = MagicMock()
    choice = MagicMock()
    msg = MagicMock()
    msg.content = answer_text
    choice.message = msg
    resp.choices = [choice]
    client.chat.complete.return_value = resp
    return client


class TestExtractTextContent:
    """Mistral SDK v3 returns message.content as str OR list of content parts."""

    def test_plain_string_passthrough(self):
        assert _extract_text_content("hello world") == "hello world"

    def test_none_returns_empty_string(self):
        """None content must NOT become the literal string 'None'."""
        assert _extract_text_content(None) == ""

    def test_list_of_text_chunks(self):
        mock_think = MagicMock()
        mock_think.thinking = ["reasoning..."]
        del mock_think.text
        mock_text = MagicMock()
        mock_text.text = "The total is $2,318.40."
        result = _extract_text_content([mock_think, mock_text])
        assert result == "The total is $2,318.40."

    def test_list_of_dicts(self):
        parts = [
            {"type": "thinking", "thinking": ["..."]},
            {"type": "text", "text": "Answer text."},
        ]
        assert _extract_text_content(parts) == "Answer text."

    def test_list_of_plain_strings(self):
        assert _extract_text_content(["Hello ", "world"]) == "Hello world"

    def test_multiple_text_chunks_concatenated(self):
        t1 = MagicMock()
        t1.text = "Hello "
        t2 = MagicMock()
        t2.text = "world"
        assert _extract_text_content([t1, t2]) == "Hello world"


class TestGenerateAnswer:
    async def test_returns_answer_and_sources(self, settings):
        mock_mistral = _make_mock_mistral("The total amount on invoice INV-2024-001 is $1,500.00.")
        result = await generate_answer(
            query="What is the total amount?",
            chunks=_make_chunks(),
            settings=settings,
            mistral_client=mock_mistral,
        )
        assert isinstance(result, QueryAnswer)
        assert result.answer == "The total amount on invoice INV-2024-001 is $1,500.00."
        assert len(result.sources) == 2
        assert all(isinstance(s, SourceCitation) for s in result.sources)

    async def test_sources_include_doc_id_page_number_snippet(self, settings):
        mock_mistral = _make_mock_mistral("Answer text.")
        result = await generate_answer(
            query="test",
            chunks=_make_chunks(),
            settings=settings,
            mistral_client=mock_mistral,
        )
        for src in result.sources:
            assert src.doc_id == "abc123"
            assert isinstance(src.page_number, int)
            assert src.page_number >= 1  # 1-indexed
            assert isinstance(src.snippet, str)
            assert len(src.snippet) > 0

    async def test_snippet_is_truncated(self, settings):
        long_text = "word " * 500
        chunks = [
            RetrievedChunk(
                doc_id="d",
                page_number=1,
                chunk_index=0,
                text=long_text,
                score=0.9,
            )
        ]
        mock_mistral = _make_mock_mistral("answer")
        result = await generate_answer(
            query="test",
            chunks=chunks,
            settings=settings,
            mistral_client=mock_mistral,
        )
        assert len(result.sources[0].snippet) <= 300

    async def test_llm_called_with_context_from_chunks(self, settings):
        mock_mistral = _make_mock_mistral("answer")
        await generate_answer(
            query="What is the total?",
            chunks=_make_chunks(),
            settings=settings,
            mistral_client=mock_mistral,
        )
        mock_mistral.chat.complete.assert_called_once()
        call_kwargs = mock_mistral.chat.complete.call_args.kwargs
        assert call_kwargs["model"] == "mistral-large-latest"
        messages = call_kwargs["messages"]
        user_msg = next(m for m in messages if m["role"] == "user")
        content = user_msg["content"]
        assert "1,500.00" in content or "1500" in content
        assert "What is the total?" in content

    async def test_system_prompt_instructs_citations(self, settings):
        mock_mistral = _make_mock_mistral("answer")
        await generate_answer(
            query="test",
            chunks=_make_chunks(),
            settings=settings,
            mistral_client=mock_mistral,
        )
        call_kwargs = mock_mistral.chat.complete.call_args.kwargs
        messages = call_kwargs["messages"]
        system_msg = next(m for m in messages if m["role"] == "system")
        content = system_msg["content"].lower()
        assert "cite" in content or "citation" in content or "source" in content

    async def test_empty_chunks_raises_generation_error(self, settings):
        mock_mistral = _make_mock_mistral("answer")
        with pytest.raises(GenerationError, match="(?i)no relevant|no context|empty"):
            await generate_answer(
                query="test",
                chunks=[],
                settings=settings,
                mistral_client=mock_mistral,
            )

    async def test_llm_error_wrapped_as_generation_error(self, settings):
        mock_mistral = MagicMock()
        mock_mistral.chat.complete.side_effect = Exception("API rate limit")
        with pytest.raises(GenerationError, match="Mistral"):
            await generate_answer(
                query="test",
                chunks=_make_chunks(),
                settings=settings,
                mistral_client=mock_mistral,
            )

    async def test_empty_llm_response_raises_generation_error(self, settings):
        """Empty content from the LLM (e.g. content-filtered) must not return 200."""
        mock_mistral = _make_mock_mistral("")
        with pytest.raises(GenerationError, match="empty"):
            await generate_answer(
                query="test",
                chunks=_make_chunks(),
                settings=settings,
                mistral_client=mock_mistral,
            )

    async def test_none_llm_content_raises_generation_error(self, settings):
        """None content from the LLM must not become the string 'None'."""
        mock_mistral = MagicMock()
        resp = MagicMock()
        choice = MagicMock()
        msg = MagicMock()
        msg.content = None
        choice.message = msg
        resp.choices = [choice]
        mock_mistral.chat.complete.return_value = resp
        with pytest.raises(GenerationError, match="empty"):
            await generate_answer(
                query="test",
                chunks=_make_chunks(),
                settings=settings,
                mistral_client=mock_mistral,
            )
