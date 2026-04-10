"""RAG retrieval evaluation harness.

Labeled eval set + metrics for comparing retrieval strategies on a
fixture vault. Lets you answer "does enabling hybrid search actually
help on this corpus?" with numbers instead of vibes.

Metrics implemented:
- Recall@k: fraction of relevant notes retrieved in the top k
- Precision@k: fraction of the top k that are relevant
- MRR: mean reciprocal rank of the FIRST relevant hit per query

A retriever here is just a callable ``query: str -> list[str]`` where
the strings are note titles in ranked order. Keeping that interface
minimal lets us plug in BM25-only, hybrid, hybrid+rerank, or anything
else without the eval harness caring about the internals.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

@dataclass
class EvalQuery:
    """One labeled eval example.

    ``relevant`` is the set of note titles that *should* appear in the
    top-k for this query. Everything else counts as noise.
    """

    question: str
    relevant: set[str]


@dataclass
class QueryMetrics:
    """Per-query metrics — useful for drill-down on which queries fail."""

    question: str
    retrieved: list[str]
    relevant: set[str]
    recall_at_k: float
    precision_at_k: float
    reciprocal_rank: float


@dataclass
class RetrieverReport:
    """Aggregate metrics for one retriever across an entire eval set."""

    name: str
    k: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    per_query: list[QueryMetrics] = field(default_factory=list)

    def summary_line(self) -> str:
        return (
            f"{self.name:<24}  R@{self.k}={self.recall_at_k:.3f}  "
            f"P@{self.k}={self.precision_at_k:.3f}  MRR={self.mrr:.3f}"
        )


# ---------------------------------------------------------------------------
# Per-query metric primitives
# ---------------------------------------------------------------------------

def recall_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = set(retrieved[:k])
    return len(top & relevant) / len(relevant)


def precision_at_k(retrieved: Sequence[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = retrieved[:k]
    if not top:
        return 0.0
    hits = sum(1 for r in top if r in relevant)
    return hits / k


def reciprocal_rank(retrieved: Sequence[str], relevant: set[str]) -> float:
    for i, title in enumerate(retrieved, start=1):
        if title in relevant:
            return 1.0 / i
    return 0.0


# ---------------------------------------------------------------------------
# Harness
# ---------------------------------------------------------------------------

Retriever = Callable[[str], list[str]]


def eval_retriever(
    name: str,
    retrieve: Retriever,
    queries: Sequence[EvalQuery],
    k: int = 5,
) -> RetrieverReport:
    """Run ``retrieve`` across every eval query and aggregate metrics."""
    per_query: list[QueryMetrics] = []
    for q in queries:
        retrieved = retrieve(q.question)
        qm = QueryMetrics(
            question=q.question,
            retrieved=list(retrieved),
            relevant=set(q.relevant),
            recall_at_k=recall_at_k(retrieved, q.relevant, k),
            precision_at_k=precision_at_k(retrieved, q.relevant, k),
            reciprocal_rank=reciprocal_rank(retrieved, q.relevant),
        )
        per_query.append(qm)

    n = max(len(per_query), 1)
    return RetrieverReport(
        name=name,
        k=k,
        recall_at_k=sum(q.recall_at_k for q in per_query) / n,
        precision_at_k=sum(q.precision_at_k for q in per_query) / n,
        mrr=sum(q.reciprocal_rank for q in per_query) / n,
        per_query=per_query,
    )


def compare(reports: Sequence[RetrieverReport]) -> str:
    """Render a multi-retriever comparison table as plain text."""
    if not reports:
        return "(no reports)"
    lines = [
        f"RAG retrieval eval — k={reports[0].k}, n_queries={len(reports[0].per_query)}",
        "-" * 60,
    ]
    for r in reports:
        lines.append(r.summary_line())
    return "\n".join(lines)
