"""Tests for the cross-encoder reranker.

Uses a FakeCrossEncoder that scores by token overlap so tests stay
offline and deterministic.
"""

from __future__ import annotations

from typing import Sequence

import pytest

from mind_loop.reranker import RerankCandidate, Reranker


class FakeCrossEncoder:
    """Deterministic overlap-counting cross-encoder."""

    def __init__(self):
        self.predict_calls = 0
        self.last_pairs: list[tuple[str, str]] = []

    def predict(self, pairs: Sequence[tuple[str, str]]) -> list[float]:
        self.predict_calls += 1
        self.last_pairs = list(pairs)
        scores = []
        for q, d in pairs:
            q_tokens = set(q.lower().split())
            d_tokens = set(d.lower().split())
            scores.append(float(len(q_tokens & d_tokens)))
        return scores


class BrokenCrossEncoder:
    def predict(self, pairs):
        raise RuntimeError("boom")


def _candidates(*rows: tuple[str, str]) -> list[RerankCandidate]:
    return [
        RerankCandidate(title=t, text=txt, meta={"title": t})
        for t, txt in rows
    ]


# ---------------------------------------------------------------------------
# Enabled / disabled
# ---------------------------------------------------------------------------

def test_disabled_reranker_is_passthrough():
    r = Reranker(model=None, model_name=None)
    assert not r.enabled
    cands = _candidates(
        ("A", "first doc"),
        ("B", "second doc"),
        ("C", "third doc"),
    )
    out = r.rerank("query", cands)
    titles = [x.title for x in out]
    assert titles == ["A", "B", "C"]
    assert all(x.score == 0.0 for x in out)


def test_disabled_reranker_respects_top_k():
    r = Reranker()
    cands = _candidates(("A", "a"), ("B", "b"), ("C", "c"))
    out = r.rerank("q", cands, top_k=2)
    assert len(out) == 2
    assert [x.title for x in out] == ["A", "B"]


def test_enabled_reranker_reorders_by_score():
    fake = FakeCrossEncoder()
    r = Reranker(model=fake)
    assert r.enabled

    # FakeCrossEncoder scores by token overlap — doc2 wins.
    cands = _candidates(
        ("A", "completely unrelated cooking recipe text"),
        ("B", "the quick brown fox jumps over the lazy dog"),
        ("C", "quick brown animal leaps over something"),
    )
    out = r.rerank("quick brown fox", cands)
    assert out[0].title == "B"  # 3-token overlap
    assert out[1].title == "C"  # 2-token overlap
    assert out[2].title == "A"  # 0-token overlap
    assert fake.predict_calls == 1


def test_reranker_top_k_truncates_sorted_output():
    fake = FakeCrossEncoder()
    r = Reranker(model=fake)
    cands = _candidates(
        ("A", "alpha"),
        ("B", "alpha beta"),
        ("C", "alpha beta gamma"),
        ("D", "alpha beta gamma delta"),
    )
    out = r.rerank("alpha beta gamma delta", cands, top_k=2)
    assert [x.title for x in out] == ["D", "C"]


def test_reranker_preserves_meta():
    fake = FakeCrossEncoder()
    r = Reranker(model=fake)
    cands = [
        RerankCandidate(title="A", text="alpha beta", meta={"path": "/a.md", "tags": ["t"]}),
        RerankCandidate(title="B", text="beta gamma", meta={"path": "/b.md", "tags": ["u"]}),
    ]
    out = r.rerank("alpha", cands)
    top = out[0]
    assert top.meta["path"] == "/a.md"
    assert top.meta["tags"] == ["t"]


def test_reranker_empty_candidates_returns_empty():
    r = Reranker(model=FakeCrossEncoder())
    assert r.rerank("query", []) == []


def test_broken_model_falls_back_to_passthrough():
    r = Reranker(model=BrokenCrossEncoder())
    cands = _candidates(("A", "a"), ("B", "b"))
    out = r.rerank("q", cands)
    assert [x.title for x in out] == ["A", "B"]
    assert all(x.score == 0.0 for x in out)


def test_mismatched_score_count_falls_back_to_passthrough():
    class ShortEncoder:
        def predict(self, pairs):
            return [0.5]  # returns 1 score for 3 pairs

    r = Reranker(model=ShortEncoder())
    cands = _candidates(("A", "a"), ("B", "b"), ("C", "c"))
    out = r.rerank("q", cands)
    assert [x.title for x in out] == ["A", "B", "C"]


def test_reranker_sends_query_text_pairs_to_model():
    fake = FakeCrossEncoder()
    r = Reranker(model=fake)
    cands = _candidates(("A", "doc a"), ("B", "doc b"))
    r.rerank("my query", cands)
    assert fake.last_pairs == [("my query", "doc a"), ("my query", "doc b")]
