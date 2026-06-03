"""Tests for comprehension engine."""

import json
from unittest.mock import patch, MagicMock, AsyncMock
from mind_loop.comprehension import ClaudeComprehension
from mind_vault.models import Note


MOCK_CLAUDE_RESPONSE = json.dumps({
    "concepts": [
        {
            "title": "Self-Attention",
            "tags": ["deep-learning", "transformers"],
            "aliases": ["self-attention mechanism"],
            "content": "Self-attention computes relationships...",
            "topic": "deep-learning",
            "links": ["Transformer Architecture"],
        }
    ],
    "source": {
        "title": "Attention Is All You Need",
        "source_type": "article",
        "summary": "Introduces the transformer architecture...",
    }
})


def test_parse_response():
    engine = ClaudeComprehension.__new__(ClaudeComprehension)
    notes, source = engine._parse_response(
        MOCK_CLAUDE_RESPONSE,
        source_url="https://example.com",
    )
    assert len(notes) == 1
    assert notes[0].title == "Self-Attention"
    assert source.title == "Attention Is All You Need"
    assert source.concept_notes == ["Self-Attention"]


def test_parse_response_invalid_json():
    engine = ClaudeComprehension.__new__(ClaudeComprehension)
    import pytest
    with pytest.raises(ValueError):
        engine._parse_response("not json", source_url="x")


def test_build_prompt():
    engine = ClaudeComprehension.__new__(ClaudeComprehension)
    prompt = engine._build_prompt(
        raw_text="Article text here",
        vault_context="Topics: deep-learning (5 notes), math (3 notes)",
    )
    assert "Article text here" in prompt
    assert "deep-learning" in prompt


def test_comprehend_calls_api():
    """Verify comprehend calls the Anthropic API and returns parsed notes."""
    mock_client = MagicMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=MOCK_CLAUDE_RESPONSE)]
    mock_client.messages.create.return_value = mock_message

    engine = ClaudeComprehension(client=mock_client)
    notes, source = engine.comprehend(
        raw_text="Article text",
        vault_context="Topics: none",
        source_url="https://example.com",
    )
    assert len(notes) == 1
    assert mock_client.messages.create.called


def test_comprehend_retries_on_api_error():
    """Verify comprehend retries 2x on API failure before raising."""
    mock_client = MagicMock()
    mock_client.messages.create.side_effect = [
        Exception("API error"),
        MagicMock(content=[MagicMock(text=MOCK_CLAUDE_RESPONSE)]),
    ]
    engine = ClaudeComprehension(client=mock_client)
    notes, source = engine.comprehend(
        raw_text="text",
        vault_context="Topics: none",
        source_url="https://example.com",
    )
    assert len(notes) == 1
    assert mock_client.messages.create.call_count == 2


def test_comprehend_vault_context_in_prompt():
    """Verify vault context is included in the prompt sent to Claude."""
    mock_client = MagicMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=MOCK_CLAUDE_RESPONSE)]
    mock_client.messages.create.return_value = mock_message

    engine = ClaudeComprehension(client=mock_client)
    engine.comprehend(
        raw_text="text",
        vault_context="Topics: deep-learning (5 notes), linear-algebra (3 notes)",
        source_url="https://example.com",
    )
    call_args = mock_client.messages.create.call_args
    prompt_text = str(call_args)
    assert "deep-learning" in prompt_text
