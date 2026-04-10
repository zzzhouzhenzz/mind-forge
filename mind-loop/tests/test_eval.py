"""Tests for the RAG eval harness + a smoke eval comparing retrievers.

Two jobs here:

1. Unit-test the primitive metric functions (recall@k, precision@k,
   reciprocal rank) so regressions on the math are obvious.

2. Run a tiny end-to-end comparison across BM25, hybrid, and
   hybrid+rerank against a fixture vault so a change that silently
   destroys retrieval quality fails CI. The fixture is deliberately
   small (6 notes, 4 queries) so the whole thing stays offline-fast
   with fake embedders / rerankers.
"""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

from mind_loop.eval import (
    EvalQuery,
    compare,
    eval_retriever,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from mind_loop.reranker import RerankCandidate, Reranker
from mind_vault.models import Note
from mind_vault.vault import Vault


# ---------------------------------------------------------------------------
# Deterministic fakes (duplicated tiny enough to stay self-contained)
# ---------------------------------------------------------------------------

DIM = 512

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
    """Closed-vocab hash embedder — zero similarity for novel tokens."""

    dim = DIM

    def __init__(self) -> None:
        self._owners: dict[int, str] = {}

    def _bucket(self, tok: str) -> int | None:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16) % DIM
        owner = self._owners.get(h)
        if owner is None:
            self._owners[h] = tok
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


class FakeCrossEncoder:
    """Token-overlap cross-encoder."""

    def predict(self, pairs):
        scores = []
        for q, d in pairs:
            q_tokens = set(_tokens(q))
            d_tokens = set(_tokens(d))
            scores.append(float(len(q_tokens & d_tokens)))
        return scores


# ---------------------------------------------------------------------------
# Primitive metric unit tests
# ---------------------------------------------------------------------------

def test_recall_at_k_basic():
    retrieved = ["A", "B", "C", "D"]
    relevant = {"B", "D", "E"}
    # Top-2 = {A, B}. Hits = {B}. Relevant = 3. -> 1/3
    assert recall_at_k(retrieved, relevant, 2) == pytest.approx(1 / 3)
    # Top-4 = everything. Hits = {B, D}. -> 2/3
    assert recall_at_k(retrieved, relevant, 4) == pytest.approx(2 / 3)


def test_recall_at_k_no_relevant_is_zero():
    assert recall_at_k(["A", "B"], set(), 2) == 0.0


def test_precision_at_k_basic():
    retrieved = ["A", "B", "C"]
    relevant = {"B"}
    assert precision_at_k(retrieved, relevant, 1) == 0.0
    assert precision_at_k(retrieved, relevant, 2) == pytest.approx(0.5)
    assert precision_at_k(retrieved, relevant, 3) == pytest.approx(1 / 3)


def test_precision_at_k_zero_k_is_zero():
    assert precision_at_k(["A"], {"A"}, 0) == 0.0


def test_reciprocal_rank_finds_first_hit():
    assert reciprocal_rank(["A", "B", "C"], {"C"}) == pytest.approx(1 / 3)
    assert reciprocal_rank(["A", "B", "C"], {"A", "B"}) == 1.0
    assert reciprocal_rank(["A", "B"], {"X"}) == 0.0


# ---------------------------------------------------------------------------
# Eval harness integration
# ---------------------------------------------------------------------------

def _seed_eval_vault(vault_root) -> Vault:
    """Populate a small RAG-themed fixture vault for the eval harness."""
    vault = Vault(vault_root, embedder=FakeEmbedder())

    vault.write_note(Note(
        title="Retrieval-Augmented Generation",
        tags=["rag", "llm"],
        content=(
            "RAG grounds LLM answers in an external knowledge base by "
            "retrieving relevant passages and passing them as context. "
            "It reduces hallucination by keeping the model anchored to "
            "cited sources."
        ),
        topic="llm",
    ))
    vault.write_note(Note(
        title="Vector Database",
        tags=["rag", "infra"],
        content=(
            "A vector database stores embeddings and supports approximate "
            "nearest-neighbor retrieval, the substrate RAG pipelines rely "
            "on. Common choices include pgvector, Qdrant, and Weaviate."
        ),
        topic="infra",
    ))
    vault.write_note(Note(
        title="BM25 Ranking",
        tags=["search", "ir"],
        content=(
            "BM25 is a bag-of-words lexical ranking function derived from "
            "the probabilistic relevance framework. It rewards term "
            "frequency with saturation and penalizes long documents."
        ),
        topic="search",
    ))
    vault.write_note(Note(
        title="Cross-Encoder Reranker",
        tags=["rag", "search"],
        content=(
            "A cross-encoder jointly encodes the query and a candidate "
            "document to produce a single relevance score. Used as a "
            "second-stage reranker on top of BM25 or dense retrieval."
        ),
        topic="search",
    ))
    vault.write_note(Note(
        title="LLM Hallucination",
        tags=["llm"],
        content=(
            "LLMs fabricate plausible-sounding but incorrect answers when "
            "the requested information is outside their training data. "
            "Grounding via retrieval mitigates this failure mode."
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


def _eval_set() -> list[EvalQuery]:
    """Labeled eval queries — each mapped to the set of 'correct' notes."""
    return [
        EvalQuery(
            question="retrieval augmented generation grounds LLM answers",
            relevant={"Retrieval-Augmented Generation"},
        ),
        EvalQuery(
            question="vector database embedding storage nearest neighbor",
            relevant={"Vector Database"},
        ),
        EvalQuery(
            question="BM25 lexical ranking term frequency saturation",
            relevant={"BM25 Ranking"},
        ),
        EvalQuery(
            question="cross encoder rerank candidates",
            relevant={"Cross-Encoder Reranker"},
        ),
    ]


def _titles(hits):
    return [h["title"] for h in hits]


def test_eval_harness_runs_all_retrievers(tmp_vault):
    vault = _seed_eval_vault(tmp_vault)
    queries = _eval_set()

    def bm25(q: str) -> list[str]:
        return _titles(vault.search(q))

    def hybrid(q: str) -> list[str]:
        return _titles(vault.hybrid_search(q, limit=10))

    reranker = Reranker(model=FakeCrossEncoder())

    def hybrid_rerank(q: str) -> list[str]:
        hits = vault.hybrid_search(q, limit=10)
        cands = []
        for h in hits:
            content = vault.read_note(h["title"]) or ""
            cands.append(RerankCandidate(
                title=h["title"], text=content, meta={},
            ))
        ranked = reranker.rerank(q, cands, top_k=10)
        return [r.title for r in ranked]

    bm25_report = eval_retriever("bm25", bm25, queries, k=3)
    hybrid_report = eval_retriever("hybrid", hybrid, queries, k=3)
    rerank_report = eval_retriever("hybrid+rerank", hybrid_rerank, queries, k=3)
    reports = [bm25_report, hybrid_report, rerank_report]

    # Hybrid and hybrid+rerank should nail R@3 = 1.0 on this corpus.
    # One eval query ("vector database embedding storage nearest
    # neighbor") deliberately phrases things in a way BM25 misses
    # entirely — this is exactly the kind of gap hybrid is meant to
    # close, and this test pins that behavior. If hybrid ever stops
    # recovering that query, something is broken.
    assert hybrid_report.recall_at_k == pytest.approx(1.0), compare(reports)
    assert rerank_report.recall_at_k == pytest.approx(1.0), compare(reports)

    # Hybrid strictly beats BM25 here — non-strict inequality would
    # also let a silently broken hybrid tie BM25 and pass.
    assert hybrid_report.recall_at_k > bm25_report.recall_at_k, compare(reports)

    # Reranker must not *hurt* MRR relative to the hybrid first stage.
    # Ties are fine; regressions are not.
    assert rerank_report.mrr >= hybrid_report.mrr, compare(reports)


def test_compare_renders_summary(tmp_vault):
    vault = _seed_eval_vault(tmp_vault)
    queries = _eval_set()[:1]
    report = eval_retriever(
        "bm25", lambda q: _titles(vault.search(q)), queries, k=3,
    )
    text = compare([report])
    assert "bm25" in text
    assert "R@3" in text
    assert "MRR" in text
