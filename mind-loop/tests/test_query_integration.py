"""End-to-end integration tests for /api/query.

Exercises the full RAG pipeline:
    rewriter -> hybrid search (BM25 + dense, RRF fused) -> reranker
    -> graph expansion -> prompt assembly -> mocked Claude subprocess
    -> response parsing -> citation extraction

The real rewriter, reranker, and embedder are all swapped for test
fakes via DI params on ``create_app``, and ``subprocess.run`` is
patched so no real Claude CLI is ever called. Everything else —
Vault, SearchIndex, VectorIndex, FTS5, and the endpoint itself —
runs for real against a temp vault.
"""

from __future__ import annotations

import hashlib
import json
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from mind_loop.api import create_app
from mind_loop.query_rewriter import QueryRewrite
from mind_loop.reranker import Reranker
from mind_vault.models import Note
from mind_vault.vault import Vault


DIM = 512
# Stopwords filtered out so common English words ("the", "is", "a") don't
# create phantom similarity between the query and unrelated notes.
STOPWORDS = frozenset({
    "the", "is", "a", "an", "of", "to", "in", "on", "and", "or",
    "for", "with", "by", "as", "it", "its", "this", "that", "these",
    "those", "at", "from", "into", "are", "was", "were", "be", "been",
    "has", "have", "had", "what", "when", "where", "why", "how", "who",
    "which", "about", "some", "any", "all", "such", "do", "does", "did",
})


def _tokens(text: str) -> list[str]:
    out = []
    for raw in text.lower().split():
        tok = raw.strip(".,;:!?()[]{}\"'`")
        if tok and tok not in STOPWORDS:
            out.append(tok)
    return out


class FakeEmbedder:
    """Deterministic token-hash embedder — no sentence-transformers needed.

    Uses a closed vocabulary built lazily at encode time: every token is
    hashed into one of DIM buckets, but each bucket is reserved for the
    first token that lands there. Later tokens hashing to an already-taken
    bucket are dropped. This keeps cosine similarity tracking *real* token
    overlap so unrelated queries produce zero-vector embeddings instead of
    phantom matches from hash collisions.
    """

    dim = DIM

    def __init__(self) -> None:
        self._bucket_owner: dict[int, str] = {}

    def _bucket(self, tok: str) -> int | None:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16) % DIM
        owner = self._bucket_owner.get(h)
        if owner is None:
            self._bucket_owner[h] = tok
            return h
        return h if owner == tok else None

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        for i, text in enumerate(texts):
            for tok in _tokens(text):
                b = self._bucket(tok)
                if b is not None:
                    out[i, b] += 1.0
        return out


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _seed_vault(vault_root) -> Vault:
    """Populate a temp vault with a small interconnected RAG knowledge graph."""
    vault = Vault(vault_root, embedder=FakeEmbedder())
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
            "nearest-neighbor retrieval, the substrate RAG pipelines rely on. "
            "Common choices include pgvector, Qdrant, and Weaviate."
        ),
        topic="infra",
    ))
    vault.write_note(Note(
        title="LLM Hallucination",
        tags=["llm"],
        content=(
            "LLMs sometimes fabricate plausible-sounding but incorrect answers "
            "when the requested information is outside their training data. "
            "RAG mitigates hallucination by retrieval over an external corpus."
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

class FakeCrossEncoder:
    """Deterministic token-overlap cross-encoder for tests."""

    def predict(self, pairs):
        scores = []
        for q, d in pairs:
            q_tokens = {
                t.strip(".,;:!?()[]{}\"'`")
                for t in q.lower().split()
            } - STOPWORDS
            d_tokens = {
                t.strip(".,;:!?()[]{}\"'`")
                for t in d.lower().split()
            } - STOPWORDS
            scores.append(float(len(q_tokens & d_tokens)))
        return scores


def test_query_endpoint_full_pipeline(tmp_vault, tmp_db, monkeypatch):
    """Rewriter -> hybrid search -> reranker -> prompt -> Claude call."""
    _seed_vault(tmp_vault)

    mock_rewriter = MagicMock()
    mock_rewriter.rewrite.return_value = QueryRewrite(
        keywords=["rag", "retrieval"],
        paraphrases=["grounded generation"],
        entities=[],
    )

    # Force the reranker to keep only the top 3 so an unrelated 4th note
    # (Kubernetes) can be dropped by the cross-encoder scoring.
    monkeypatch.setattr("mind_loop.api.config.RERANKER_TOP_K", 3)

    app = create_app(
        db_path=tmp_db,
        api_key="test-key",
        vault_dir=tmp_vault,
        query_rewriter=mock_rewriter,
        reranker=Reranker(model=FakeCrossEncoder()),
        embedder=FakeEmbedder(),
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

    # Claude subprocess received a prompt that contains:
    #   - the "Relevant Notes" section header
    #   - the primary RAG note (direct hybrid-search hit)
    #   - the two linked neighbors (hybrid may pull them as direct hits,
    #     or graph expansion pulls them in as related — either way they
    #     must appear somewhere in the prompt)
    assert mock_run.call_count == 1
    call_kwargs = mock_run.call_args.kwargs
    prompt = call_kwargs["input"]
    assert "## Relevant Notes" in prompt
    assert "Retrieval-Augmented Generation" in prompt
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
        reranker=Reranker(),
        embedder=FakeEmbedder(),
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
        reranker=Reranker(),
        embedder=FakeEmbedder(),
    )
    client = TestClient(app)

    resp = client.post("/api/query", json={"question": "anything"})
    assert resp.status_code == 401
    # No rewriter call should have been made on unauth'd request.
    mock_rewriter.rewrite.assert_not_called()
