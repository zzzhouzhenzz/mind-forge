"""LLM-driven query rewriter for mind-loop RAG.

Pre-retrieval prompt optimization: turns a user question into a structured set
of search terms (keywords, paraphrases, entities) that vault.search can union
together. A user asking "how do LLMs avoid making stuff up" gets rewritten into
keywords like ["hallucination", "grounded generation", "rag"] so the vault
actually finds the relevant notes instead of matching nothing.

Uses sonnet by default (via config.QUERY_REWRITE_MODEL) — better synonym
expansion and entity extraction than haiku at a small latency cost.

Falls back to a naive whitespace-split on any failure — queries must never
fail because the rewriter broke. Failures are logged, not raised.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from dataclasses import dataclass, field

from mind_loop import config

logger = logging.getLogger(__name__)


_REWRITE_PROMPT_TEMPLATE = """You are a search query optimizer for a personal knowledge vault.

The vault is an Obsidian-style collection of atomic concept notes on topics like \
machine learning, large language models, software engineering, infrastructure, \
and related subjects. Notes use concept-oriented titles (e.g. "LLM Hallucination", \
"Retrieval-Augmented Generation") and may phrase ideas very differently from how \
a user phrases a question in natural language.

Your job: transform the user's question into search terms that will match \
relevant notes even when the wording differs. Expand synonyms, normalize to \
root forms, and extract any specific technical terms that should match exactly.

User question:
{question}

Return ONLY a JSON object matching this schema — no prose, no markdown fences:
{{
  "keywords": ["3-8 lowercase content words, no stopwords, singular form"],
  "paraphrases": ["2-3 short restatements using synonyms a concept note might use"],
  "entities": ["specific technical terms, proper nouns, paper or product names"]
}}
"""


_REWRITE_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "keywords": {"type": "array", "items": {"type": "string"}},
        "paraphrases": {"type": "array", "items": {"type": "string"}},
        "entities": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["keywords", "paraphrases", "entities"],
})


# Minimal English stopword list used only by the naive fallback. The LLM
# rewriter is the primary path; this is just a safety net that matches the
# pre-rewriter behavior so we never regress.
_FALLBACK_STOPWORDS = frozenset({
    "what", "when", "where", "why", "how", "does", "do", "did", "is", "are",
    "was", "were", "the", "and", "for", "with", "that", "this", "from",
    "into", "about", "have", "has", "had", "can", "could", "should", "would",
    "will", "shall", "may", "might", "must", "ought", "there", "their",
    "they", "them", "some", "any", "all",
})


@dataclass
class QueryRewrite:
    """Structured rewrite of a user question for hybrid retrieval."""

    keywords: list[str] = field(default_factory=list)
    paraphrases: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)

    @property
    def search_terms(self) -> list[str]:
        """Unique, lowercased, non-empty terms to feed into vault.search.

        Order: keywords first (highest signal), then entities, then paraphrases.
        Duplicates (after lowercase/strip) are removed, preserving first occurrence.
        """
        seen: dict[str, None] = {}
        for term in self.keywords + self.entities + self.paraphrases:
            key = term.strip().lower()
            if key and key not in seen:
                seen[key] = None
        return list(seen.keys())

    @property
    def is_empty(self) -> bool:
        return not (self.keywords or self.paraphrases or self.entities)


def _naive_fallback(question: str) -> QueryRewrite:
    """Degenerate rewrite used when Claude is unavailable or returns bad output.

    Matches the pre-rewriter behavior (whitespace split, drop short words,
    drop English stopwords) so falling back is never worse than the old path.
    """
    words = [w.lower().strip(".,?!:;\"'()[]") for w in question.split()]
    keywords = [
        w for w in words
        if len(w) > 3 and w not in _FALLBACK_STOPWORDS
    ]
    return QueryRewrite(keywords=keywords)


class ClaudeQueryRewriter:
    """Rewrites a user question into structured search terms via `claude -p`.

    All Claude failures (missing CLI, timeout, non-zero exit, malformed JSON,
    is_error flag) are caught and surfaced as the naive fallback. The caller
    always gets a usable QueryRewrite.
    """

    def __init__(
        self,
        model: str | None = None,
        timeout: float = 30.0,
        claude_path: str | None = None,
    ):
        self._model = model or config.QUERY_REWRITE_MODEL
        self._timeout = timeout
        self._claude_path = claude_path or shutil.which("claude")

    def rewrite(self, question: str) -> QueryRewrite:
        """Return a structured rewrite of `question` for retrieval.

        Never raises — any failure degrades to _naive_fallback(question).
        """
        if not self._claude_path:
            logger.warning("claude CLI not found; using naive fallback rewriter")
            return _naive_fallback(question)

        prompt = _REWRITE_PROMPT_TEMPLATE.format(question=question)
        cmd = [
            self._claude_path, "-p",
            "--model", self._model,
            "--output-format", "json",
            "--json-schema", _REWRITE_SCHEMA,
            "--permission-mode", "bypassPermissions",
            "--no-session-persistence",
        ]

        try:
            result = subprocess.run(
                cmd,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=self._timeout,
            )
        except subprocess.TimeoutExpired:
            logger.warning(
                "Query rewriter timed out after %ss; falling back to naive split",
                self._timeout,
            )
            return _naive_fallback(question)
        except OSError as exc:
            logger.warning("Query rewriter subprocess failed: %s; falling back", exc)
            return _naive_fallback(question)

        if result.returncode != 0:
            logger.warning(
                "Query rewriter CLI exited %d: %s",
                result.returncode,
                result.stderr[:200] if result.stderr else "(no stderr)",
            )
            return _naive_fallback(question)

        parsed = self._parse_cli_response(result.stdout)
        if parsed is None:
            return _naive_fallback(question)

        rewrite = QueryRewrite(
            keywords=[str(k).lower().strip() for k in parsed.get("keywords", []) if k],
            paraphrases=[str(p).strip() for p in parsed.get("paraphrases", []) if p],
            entities=[str(e).strip() for e in parsed.get("entities", []) if e],
        )

        if rewrite.is_empty:
            logger.warning(
                "Query rewriter returned empty rewrite for %r; falling back",
                question[:80],
            )
            return _naive_fallback(question)

        return rewrite

    def _parse_cli_response(self, stdout: str) -> dict | None:
        """Parse `claude -p --output-format json` output into the structured dict.

        Returns None if anything about the response is wrong. Caller uses the
        None return to trigger fallback.
        """
        try:
            outer = json.loads(stdout)
        except json.JSONDecodeError as exc:
            logger.warning("Query rewriter returned non-JSON: %s", exc)
            return None

        if not isinstance(outer, dict):
            logger.warning("Query rewriter outer payload was not a dict")
            return None

        if outer.get("is_error"):
            logger.warning(
                "Query rewriter Claude error: %s",
                outer.get("result", "")[:200],
            )
            return None

        # --json-schema puts parsed data in structured_output. Fall back to
        # parsing `result` as a JSON string if structured_output is missing.
        data = outer.get("structured_output")
        if not data:
            raw = outer.get("result")
            if not raw:
                logger.warning("Query rewriter returned no structured_output or result")
                return None
            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, TypeError) as exc:
                logger.warning("Query rewriter result was not parseable JSON: %s", exc)
                return None

        if not isinstance(data, dict):
            logger.warning("Query rewriter structured payload was not a dict")
            return None

        return data
