"""Tests for the LLM-driven query rewriter.

The rewriter must never raise — every Claude failure mode degrades to the
naive fallback, so queries keep working even when Claude is unavailable.
These tests exercise the happy path plus every documented failure path.
"""

from __future__ import annotations

import json
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from mind_loop.query_rewriter import (
    ClaudeQueryRewriter,
    QueryRewrite,
    _naive_fallback,
)


def _mock_run(stdout: str = "", returncode: int = 0, stderr: str = "") -> MagicMock:
    """Build a fake subprocess.CompletedProcess for subprocess.run mocks."""
    m = MagicMock()
    m.stdout = stdout
    m.stderr = stderr
    m.returncode = returncode
    return m


def _cli_response(structured: dict, is_error: bool = False) -> str:
    """Shape a fake `claude -p --output-format json` stdout payload."""
    return json.dumps({
        "structured_output": structured,
        "result": "",
        "is_error": is_error,
    })


# ---------------------------------------------------------------------------
# QueryRewrite dataclass
# ---------------------------------------------------------------------------

def test_search_terms_dedup_and_lowercase():
    rw = QueryRewrite(
        keywords=["Hallucination", "hallucination", "grounded"],
        entities=["RAG", "rag"],
        paraphrases=["Grounded Generation"],
    )
    terms = rw.search_terms
    assert terms == ["hallucination", "grounded", "rag", "grounded generation"]


def test_search_terms_strips_empty():
    rw = QueryRewrite(keywords=["valid", "  ", ""], entities=[], paraphrases=[])
    assert rw.search_terms == ["valid"]


def test_is_empty():
    assert QueryRewrite().is_empty is True
    assert QueryRewrite(keywords=["x"]).is_empty is False


# ---------------------------------------------------------------------------
# _naive_fallback
# ---------------------------------------------------------------------------

def test_naive_fallback_drops_stopwords():
    rw = _naive_fallback("What is the RAG pattern for LLMs")
    assert "what" not in rw.keywords
    assert "the" not in rw.keywords
    assert "for" not in rw.keywords
    # "llms" survives (4 chars, not a stopword)
    assert "llms" in rw.keywords
    assert "pattern" in rw.keywords


def test_naive_fallback_strips_punctuation():
    rw = _naive_fallback("How does retrieval work, really?")
    assert "retrieval" in rw.keywords
    assert "really" in rw.keywords
    assert "really?" not in rw.keywords


def test_naive_fallback_drops_short_words():
    rw = _naive_fallback("I am at the bar")
    # All tokens are either stopwords or ≤3 chars
    assert rw.keywords == []


# ---------------------------------------------------------------------------
# ClaudeQueryRewriter — happy path
# ---------------------------------------------------------------------------

def test_rewrite_happy_path():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = _cli_response({
        "keywords": ["hallucination", "grounded", "retrieval"],
        "paraphrases": ["how do LLMs stay factual"],
        "entities": ["RAG"],
    })
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)):
        rw = rewriter.rewrite("how do LLMs avoid making stuff up")

    assert "hallucination" in rw.keywords
    assert "grounded" in rw.keywords
    assert rw.entities == ["RAG"]
    assert rw.paraphrases == ["how do LLMs stay factual"]
    # entities appear lowercased in the dedup'd search_terms
    assert "rag" in rw.search_terms


def test_rewrite_happy_path_parses_result_field_fallback():
    """When structured_output is missing, we parse `result` as a JSON string."""
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    inner = json.dumps({
        "keywords": ["embedding"],
        "paraphrases": [],
        "entities": ["Word2Vec"],
    })
    outer = json.dumps({"result": inner, "is_error": False})
    with patch("subprocess.run", return_value=_mock_run(stdout=outer)):
        rw = rewriter.rewrite("what are word embeddings")

    assert rw.keywords == ["embedding"]
    assert rw.entities == ["Word2Vec"]


def test_rewrite_lowercases_keywords_preserves_entity_case():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = _cli_response({
        "keywords": ["RETRIEVAL", "Generation"],
        "paraphrases": [],
        "entities": ["BERT", "GPT-4"],
    })
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)):
        rw = rewriter.rewrite("explain rag")

    assert rw.keywords == ["retrieval", "generation"]
    # entities keep original case — only search_terms lowercases them
    assert rw.entities == ["BERT", "GPT-4"]


# ---------------------------------------------------------------------------
# ClaudeQueryRewriter — fallback paths
# ---------------------------------------------------------------------------

def test_fallback_when_cli_not_found():
    rewriter = ClaudeQueryRewriter(claude_path=None)
    # shutil.which also returns None — force both
    rewriter._claude_path = None
    rw = rewriter.rewrite("what is retrieval augmented generation")
    assert "retrieval" in rw.keywords
    assert "augmented" in rw.keywords
    assert "generation" in rw.keywords


def test_fallback_on_nonzero_exit():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    with patch(
        "subprocess.run",
        return_value=_mock_run(returncode=1, stderr="boom"),
    ):
        rw = rewriter.rewrite("what is rag")
    assert isinstance(rw, QueryRewrite)
    # degraded to naive fallback, which keeps content words >3 chars
    assert "what" not in rw.keywords


def test_fallback_on_malformed_outer_json():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    with patch("subprocess.run", return_value=_mock_run(stdout="not json")):
        rw = rewriter.rewrite("test question about things")
    assert isinstance(rw, QueryRewrite)
    assert "question" in rw.keywords
    assert "things" in rw.keywords


def test_fallback_on_is_error_flag():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = json.dumps({
        "result": "rate limit exceeded",
        "is_error": True,
    })
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)):
        rw = rewriter.rewrite("tell me about vectors")
    assert isinstance(rw, QueryRewrite)
    assert "vectors" in rw.keywords


def test_fallback_on_empty_rewrite():
    """If Claude returns an all-empty rewrite, fall back rather than starve search."""
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = _cli_response({
        "keywords": [],
        "paraphrases": [],
        "entities": [],
    })
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)):
        rw = rewriter.rewrite("what is a transformer architecture")
    assert "transformer" in rw.keywords
    assert "architecture" in rw.keywords


def test_fallback_on_timeout():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")

    def _raise_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="claude", timeout=30)

    with patch("subprocess.run", side_effect=_raise_timeout):
        rw = rewriter.rewrite("test timeout handling please")
    assert isinstance(rw, QueryRewrite)
    assert "timeout" in rw.keywords


def test_fallback_on_oserror():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    with patch("subprocess.run", side_effect=OSError("no such file")):
        rw = rewriter.rewrite("test oserror path")
    assert isinstance(rw, QueryRewrite)


def test_fallback_on_non_dict_outer():
    """Outer payload must be a dict; lists or strings degrade to fallback."""
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    with patch("subprocess.run", return_value=_mock_run(stdout='["not", "a", "dict"]')):
        rw = rewriter.rewrite("handle a list outer payload case")
    assert isinstance(rw, QueryRewrite)
    assert "handle" in rw.keywords


def test_fallback_on_non_dict_structured_output():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = json.dumps({"structured_output": ["not", "a", "dict"]})
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)):
        rw = rewriter.rewrite("handle non-dict structured output case")
    assert isinstance(rw, QueryRewrite)
    assert "handle" in rw.keywords


# ---------------------------------------------------------------------------
# ClaudeQueryRewriter — CLI invocation shape
# ---------------------------------------------------------------------------

def test_rewriter_passes_model_flag():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude", model="sonnet")
    payload = _cli_response({"keywords": ["x"], "paraphrases": [], "entities": []})
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)) as mock_run:
        rewriter.rewrite("any question")

    called_cmd = mock_run.call_args[0][0]
    assert "--model" in called_cmd
    assert called_cmd[called_cmd.index("--model") + 1] == "sonnet"
    assert "--json-schema" in called_cmd
    assert "--no-session-persistence" in called_cmd


def test_rewriter_passes_question_as_stdin():
    rewriter = ClaudeQueryRewriter(claude_path="/fake/claude")
    payload = _cli_response({"keywords": ["x"], "paraphrases": [], "entities": []})
    with patch("subprocess.run", return_value=_mock_run(stdout=payload)) as mock_run:
        rewriter.rewrite("how do embeddings work")

    kwargs = mock_run.call_args.kwargs
    assert "how do embeddings work" in kwargs["input"]
