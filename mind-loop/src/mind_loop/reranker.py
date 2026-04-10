"""Cross-encoder reranker — second-stage re-scoring for RAG retrieval.

First-stage retrieval (BM25, dense, or RRF hybrid) is fast but coarse:
every candidate is scored independently, with no joint view of query
and document. A cross-encoder re-scores each (query, candidate_text)
pair together, which is much slower per pair but dramatically sharper
on semantic relevance. We run it on the top-N candidates only so the
total cost is bounded.

Model: sentence-transformers' CrossEncoder wrapping a HuggingFace
seq-classification head (MS-MARCO MiniLM by default). ~90MB, ~20ms per
pair on CPU, sub-ms on GPU.

Design:
- Opt-in via ``config.RERANKER_MODEL``. When None, callers should skip
  the reranker entirely and pass first-stage results straight through.
- Lazy model load — construction is free; the first ``rerank()`` call
  pays the download + load cost.
- Never raises. On any failure (import error, model load fails,
  out-of-memory, etc.) the reranker logs a warning and returns the
  input order unchanged so the query still succeeds.
- The reranker itself is pure logic — it does NOT read the vault.
  Callers pass in (title, text) pairs already materialized so the
  reranker stays testable without any filesystem setup.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol, Sequence

logger = logging.getLogger(__name__)


@dataclass
class RerankCandidate:
    """A single candidate passed into the reranker."""

    title: str
    text: str
    # Free-form metadata ferried through unchanged — path, tags, first-stage
    # score, etc. The reranker treats this as opaque payload.
    meta: dict


@dataclass
class RerankedResult:
    """A reranked hit. ``score`` is the cross-encoder logit (higher = better)."""

    title: str
    text: str
    meta: dict
    score: float


class CrossEncoderModel(Protocol):
    """Minimal protocol for anything that can score (query, doc) pairs.

    sentence-transformers' CrossEncoder implements this natively via
    ``.predict(list_of_pairs)``. Tests pass a FakeCrossEncoder that
    returns deterministic scores.
    """

    def predict(self, pairs: Sequence[tuple[str, str]]) -> Sequence[float]:
        ...  # pragma: no cover - protocol


class SentenceTransformerCrossEncoder:
    """Lazy wrapper around sentence-transformers CrossEncoder."""

    def __init__(self, model_name: str):
        self.model_name = model_name
        self._model: CrossEncoderModel | None = None

    def _load(self) -> CrossEncoderModel:
        if self._model is None:
            from sentence_transformers import CrossEncoder
            logger.info("Loading CrossEncoder model: %s", self.model_name)
            self._model = CrossEncoder(self.model_name)
        return self._model

    def predict(self, pairs: Sequence[tuple[str, str]]) -> Sequence[float]:
        if not pairs:
            return []
        scores = self._load().predict(list(pairs))
        # sentence-transformers returns a numpy array; normalize to list[float].
        try:
            return [float(s) for s in scores]
        except TypeError:
            return [float(scores)]


class Reranker:
    """Cross-encoder reranker. Silently no-ops on any failure."""

    def __init__(
        self,
        model: CrossEncoderModel | None = None,
        model_name: str | None = None,
    ):
        """
        Args:
            model: A pre-constructed cross-encoder (for tests / DI).
            model_name: If ``model`` is None, a SentenceTransformerCrossEncoder
                wrapping this model name is constructed lazily on first use.
                If both are None, the reranker is disabled: ``rerank``
                returns its input order unchanged.
        """
        self._model = model
        self._model_name = model_name

    @property
    def enabled(self) -> bool:
        return self._model is not None or bool(self._model_name)

    def _resolve_model(self) -> CrossEncoderModel | None:
        if self._model is not None:
            return self._model
        if self._model_name:
            try:
                self._model = SentenceTransformerCrossEncoder(self._model_name)
            except Exception as exc:
                logger.warning(
                    "Failed to construct cross-encoder %s: %s — reranker disabled",
                    self._model_name, exc,
                )
                self._model_name = None
                return None
            return self._model
        return None

    def rerank(
        self,
        query: str,
        candidates: Sequence[RerankCandidate],
        top_k: int | None = None,
    ) -> list[RerankedResult]:
        """Score each candidate against the query and return sorted top-k.

        A disabled / broken reranker returns the candidates in their
        input order, each tagged with score 0.0, truncated to ``top_k``.
        """
        if not candidates:
            return []

        model = self._resolve_model()

        if model is None:
            # Passthrough — no reranker.
            out = [
                RerankedResult(
                    title=c.title, text=c.text, meta=dict(c.meta), score=0.0,
                )
                for c in candidates
            ]
            return out if top_k is None else out[:top_k]

        pairs = [(query, c.text) for c in candidates]
        try:
            scores = model.predict(pairs)
        except Exception as exc:
            logger.warning(
                "Cross-encoder predict failed on %d pairs: %s — passthrough",
                len(pairs), exc,
            )
            out = [
                RerankedResult(
                    title=c.title, text=c.text, meta=dict(c.meta), score=0.0,
                )
                for c in candidates
            ]
            return out if top_k is None else out[:top_k]

        if len(scores) != len(candidates):
            logger.warning(
                "Reranker returned %d scores for %d candidates — passthrough",
                len(scores), len(candidates),
            )
            out = [
                RerankedResult(
                    title=c.title, text=c.text, meta=dict(c.meta), score=0.0,
                )
                for c in candidates
            ]
            return out if top_k is None else out[:top_k]

        ranked = sorted(
            (
                RerankedResult(
                    title=c.title,
                    text=c.text,
                    meta=dict(c.meta),
                    score=float(s),
                )
                for c, s in zip(candidates, scores)
            ),
            key=lambda r: r.score,
            reverse=True,
        )
        return ranked if top_k is None else ranked[:top_k]
