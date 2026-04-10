"""End-to-end integration tests for /api/query.

Exercises the full RAG pipeline:
    rewriter -> vault search (FTS5) -> graph expansion -> prompt assembly
    -> mocked Claude subprocess -> response parsing -> citation extraction

The real rewriter is swapped for a MagicMock via the `query_rewriter` DI
param, and `subprocess.run` in `mind_loop.api` is patched so no real Claude
CLI call is made. Everything else — Vault, SearchIndex, FTS5, and the
endpoint itself — runs for real against a temp vault.
"""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from mind_loop.api import create_app
from mind_loop.query_rewriter import QueryRewrite
from mind_vault.models import Note
from mind_vault.vault import Vault


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _seed_vault(vault_root) -> Vault:
    """Populate a temp vault with a small interconnected RAG knowledge graph."""
    vault = Vault(vault_root)
    vault.write_note(Note(
        title="Retrieval-Augmented Generation",
        tags=["rag", "llm"],
        content=(
            "RAG grounds LLM answers in an external knowledge base by retrieving "
            "relevant passages and passing them as context. See [[Vector Database]] "
            "for the storage substrate and [[LLM Hallucination]] for the problem "
            "it addresses."
        ),
        topic="llm",
        links=["Vector Database", "LLM Hallucination"],
    ))
    vault.write_note(Note(
        title="Vector Database",
        tags=["rag", "infra"],
        content=(
            "A vector database stores embeddings and supports approximate "
            "nearest-neighbor search. Common choices include pgvector, Qdrant, "
            "and Weaviate."
        ),
        topic="infra",
    ))
    vault.write_note(Note(
        title="LLM Hallucination",
        tags=["llm"],
        content=(
            "LLMs sometimes fabricate plausible-sounding but incorrect answers "
            "when the requested information is outside their training data or "
            "parametric memory is fuzzy."
        ),
        topic="llm",
    ))
    vault.write_note(Note(
        title="Kubernetes Scheduling",
        tags=["infra", "k8s"],
        content="Unrelated infra note about pod scheduling and taints.",
        topic="infra",
    ))
    return vault


def _fake_claude_result(answer: str, citations: list[str]) -> MagicMock:
    """Build a CompletedProcess-shaped mock matching what subprocess.run returns."""
    result = MagicMock()
    result.returncode = 0
    result.stderr = ""
    inner = json.dumps({"answer": answer, "citations": citations})
    # Claude CLI wraps the model output in {"result": "..."} when
    # --output-format json is used.
    result.stdout = json.dumps({"result": inner})
    return result


# ---------------------------------------------------------------------------
# Full pipeline
# ---------------------------------------------------------------------------

def test_query_endpoint_full_pipeline(tmp_vault, tmp_db):
    """Rewriter -> vault search -> graph expansion -> prompt -> Claude call."""
    _seed_vault(tmp_vault)

    mock_rewriter = MagicMock()
    mock_rewriter.rewrite.return_value = QueryRewrite(
        keywords=["rag", "retrieval"],
        paraphrases=["grounded generation"],
        entities=[],
    )

    app = create_app(
        db_path=tmp_db,
        api_key="test-key",
        vault_dir=tmp_vault,
        query_rewriter=mock_rewriter,
    )
    client = TestClient(app)

    with patch("mind_loop.api.subprocess.run") as mock_run:
        mock_run.return_value = _fake_claude_result(
            answer="RAG grounds LLMs via [[Retrieval-Augmented Generation]].",
            citations=["Retrieval-Augmented Generation"],
        )

        resp = client.post(
            "/api/query",
            json={"question": "what is rag"},
            headers={"X-API-Key": "test-key"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "Retrieval-Augmented Generation" in body["citations"]
    assert "[[Retrieval-Augmented Generation]]" in body["answer"]

    # Rewriter was actually invoked with the user question.
    mock_rewriter.rewrite.assert_called_once_with("what is rag")

    # Claude subprocess received a prompt that includes:
    #   - the primary match (a direct FTS5 hit)
    #   - the wikilink neighbors pulled in by 1-hop graph expansion
    #   - both section headers from the grounded-generation prompt
    assert mock_run.call_count == 1
    call_kwargs = mock_run.call_args.kwargs
    prompt = call_kwargs["input"]
    assert "## Relevant Notes" in prompt
    assert "Retrieval-Augmented Generation" in prompt
    # Graph expansion: these are wikilink neighbors, not direct FTS5 hits for
    # "rag"/"retrieval"/"grounded generation".
    assert "## Related Notes" in prompt
    assert "Vector Database" in prompt
    assert "LLM Hallucination" in prompt
    # Unrelated notes may appear in the Vault Index orientation block, but
    # must not have their body content pulled into Relevant/Related Notes.
    # The note body contains the distinctive string "pod scheduling and taints".
    assert "pod scheduling and taints" not in prompt


def test_query_endpoint_zero_hit_short_circuit(tmp_vault, tmp_db):
    """When the vault has nothing, skip Claude and return an honest 'not found'."""
    _seed_vault(tmp_vault)

    mock_rewriter = MagicMock()
    mock_rewriter.rewrite.return_value = QueryRewrite(
        keywords=["zebrafish", "supercalifragilistic"],
        paraphrases=[],
        entities=[],
    )

    app = create_app(
        db_path=tmp_db,
        api_key="test-key",
        vault_dir=tmp_vault,
        query_rewriter=mock_rewriter,
    )
    client = TestClient(app)

    with patch("mind_loop.api.subprocess.run") as mock_run:
        resp = client.post(
            "/api/query",
            json={"question": "what do zebrafish know about compilers"},
            headers={"X-API-Key": "test-key"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["citations"] == []
    assert "could not find any notes" in body["answer"].lower()
    # We should never have called Claude on an empty retrieval.
    mock_run.assert_not_called()


def test_query_endpoint_requires_auth(tmp_vault, tmp_db):
    mock_rewriter = MagicMock()
    app = create_app(
        db_path=tmp_db,
        api_key="test-key",
        vault_dir=tmp_vault,
        query_rewriter=mock_rewriter,
    )
    client = TestClient(app)

    resp = client.post("/api/query", json={"question": "anything"})
    assert resp.status_code == 401
    # No rewriter call should have been made on unauth'd request.
    mock_rewriter.rewrite.assert_not_called()
