"""FastAPI server for mind-loop — receives link submissions, queues them, and answers questions."""

import json
import logging
import re
import sqlite3
import subprocess
import threading
import time
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

from mind_loop import config
from mind_loop.models import QueueStatus
from mind_loop.query_rewriter import ClaudeQueryRewriter, QueryRewrite
from mind_loop.queue import LinkQueue
from mind_loop.reranker import RerankCandidate, Reranker
from mind_vault.vault import Vault

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class LinkRequest(BaseModel):
    url: str
    tags: list[str] = []

    @field_validator("url")
    @classmethod
    def url_must_not_be_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("url must not be empty")
        return v


class LinkResponse(BaseModel):
    id: Optional[int]
    url: str
    tags: list[str]
    status: str
    error: str
    created_at: str


class QueryRequest(BaseModel):
    question: str
    context: list[dict] = []  # prior Q&A pairs for follow-ups

    @field_validator("question")
    @classmethod
    def question_must_not_be_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("question must not be empty")
        return v


class QueryResponse(BaseModel):
    answer: str
    citations: list[str]
    model: str


# ---------------------------------------------------------------------------
# Rate limiter (in-memory, per-app instance, resets each minute)
# ---------------------------------------------------------------------------

class RateLimiter:
    """Simple in-memory rate limiter: max N requests per 60-second window."""

    def __init__(self, limit: int):
        self.limit = limit
        self._count = 0
        self._window_start = time.monotonic()
        self._lock = threading.Lock()

    def check(self) -> bool:
        """Return True if request is allowed, False if rate limit exceeded."""
        with self._lock:
            now = time.monotonic()
            if now - self._window_start >= 60.0:
                self._count = 0
                self._window_start = now
            if self._count >= self.limit:
                return False
            self._count += 1
            return True


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------

def create_app(
    db_path: Path,
    api_key: str,
    vault_dir: Path | None = None,
    query_rewriter: ClaudeQueryRewriter | None = None,
    reranker: Reranker | None = None,
    embedder=None,
) -> FastAPI:
    """Create and configure the FastAPI application.

    Args:
        db_path: Path to SQLite database file.
        api_key: Expected value of X-API-Key header.
        vault_dir: Path to Obsidian vault (defaults to config.VAULT_DIR).
        query_rewriter: Injected rewriter instance (for tests). Defaults to
            a real ClaudeQueryRewriter using config.QUERY_REWRITE_MODEL.
        reranker: Injected reranker instance (for tests). Defaults to a
            Reranker wrapping config.RERANKER_MODEL. Pass Reranker() to
            disable reranking entirely.
        embedder: Optional embedder passed through to the underlying Vault
            for tests that want deterministic dense retrieval without
            loading sentence-transformers.

    Returns:
        Configured FastAPI app instance.
    """
    app = FastAPI(title="mind-loop-api")
    queue = LinkQueue(db_path=db_path)
    vault = Vault(vault_dir or config.VAULT_DIR, embedder=embedder)
    rate_limiter = RateLimiter(limit=config.RATE_LIMIT_PER_MINUTE)
    rewriter = query_rewriter or ClaudeQueryRewriter()
    reranker_ = reranker if reranker is not None else Reranker(
        model_name=config.RERANKER_MODEL,
    )

    # ------------------------------------------------------------------
    # Auth helper
    # ------------------------------------------------------------------

    def _require_auth(x_api_key: Optional[str]) -> None:
        if not x_api_key or x_api_key != api_key:
            raise HTTPException(status_code=401, detail="Unauthorized")

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    @app.post("/api/links", status_code=201, response_model=LinkResponse)
    def add_link(
        body: LinkRequest,
        x_api_key: Optional[str] = Header(default=None),
    ):
        """Accept a new link, validate auth, apply rate limiting, enqueue."""
        _require_auth(x_api_key)

        if not rate_limiter.check():
            raise HTTPException(status_code=429, detail="Rate limit exceeded")

        item = queue.add(url=body.url, tags=body.tags)
        if item is None:
            raise HTTPException(status_code=409, detail="Duplicate URL")

        return LinkResponse(
            id=item.id,
            url=item.url,
            tags=item.tags,
            status=item.status.value,
            error=item.error,
            created_at=item.created_at,
        )

    @app.get("/api/links", response_model=list[LinkResponse])
    def list_links(
        status: Optional[str] = None,
        x_api_key: Optional[str] = Header(default=None),
    ):
        """Return all queue items, optionally filtered by status."""
        _require_auth(x_api_key)

        if status:
            try:
                qs = QueueStatus(status)
            except ValueError:
                raise HTTPException(status_code=422, detail=f"Unknown status: {status}")
            items = queue.list_by_status(qs)
        else:
            items = queue.list_all()

        return [
            LinkResponse(
                id=item.id,
                url=item.url,
                tags=item.tags,
                status=item.status.value,
                error=item.error,
                created_at=item.created_at,
            )
            for item in items
        ]

    @app.get("/api/status")
    def get_status(x_api_key: Optional[str] = Header(default=None)):
        """Return counts of queue items by status."""
        _require_auth(x_api_key)

        all_items = queue.list_all()
        counts: dict[str, int] = {s.value: 0 for s in QueueStatus}
        for item in all_items:
            counts[item.status.value] += 1

        return counts

    # ------------------------------------------------------------------
    # Query endpoint
    # ------------------------------------------------------------------

    @app.post("/api/query", response_model=QueryResponse)
    def query_vault(
        body: QueryRequest,
        x_api_key: Optional[str] = Header(default=None),
    ):
        """Answer a question using vault knowledge via Claude."""
        _require_auth(x_api_key)

        # 1. Rewrite the question into structured search terms via Claude.
        #    This is pre-retrieval prompt optimization — synonyms, paraphrases,
        #    and entity extraction so vault.search actually finds relevant
        #    notes even when the user's phrasing differs from the note titles.
        rewrite: QueryRewrite = rewriter.rewrite(body.question)
        logger.info(
            "Query rewrite for %r: %d keywords, %d paraphrases, %d entities",
            body.question[:80],
            len(rewrite.keywords),
            len(rewrite.paraphrases),
            len(rewrite.entities),
        )

        # 2. First-stage retrieval: hybrid search (BM25 + dense, RRF fused).
        #    We compose one retrieval string per rewritten facet and union
        #    their hits via hit-count scoring so a note matched by multiple
        #    facets bubbles above a note matched by just one.
        first_stage_hits: dict[str, dict] = {}
        hit_counts: dict[str, int] = {}
        for term in rewrite.search_terms or [body.question]:
            for result in vault.hybrid_search(
                term, limit=config.RERANKER_CANDIDATES,
            ):
                title = result["title"]
                first_stage_hits.setdefault(title, result)
                hit_counts[title] = hit_counts.get(title, 0) + 1

        # As a safety net for one-word / tokenizer-hostile questions where
        # the rewriter produced nothing useful, also run the raw question
        # through hybrid search.
        for result in vault.hybrid_search(
            body.question, limit=config.RERANKER_CANDIDATES,
        ):
            title = result["title"]
            first_stage_hits.setdefault(title, result)
            hit_counts.setdefault(title, 0)
            hit_counts[title] += 1

        ranked_titles = sorted(
            hit_counts.items(), key=lambda kv: kv[1], reverse=True,
        )
        # 3. Second-stage rerank: cross-encoder over the (query, note-body)
        #    pairs gives a much sharper ranking than first-stage fusion.
        #    If the reranker is disabled / fails, this degrades to the
        #    first-stage order.
        rerank_candidates: list[RerankCandidate] = []
        for title, _ in ranked_titles[: config.RERANKER_CANDIDATES]:
            content = vault.read_note(title)
            if not content:
                continue
            rerank_candidates.append(RerankCandidate(
                title=title,
                text=content,
                meta={"title": title},
            ))

        reranked = reranker_.rerank(
            body.question, rerank_candidates, top_k=config.RERANKER_TOP_K,
        )
        primary_titles = [r.title for r in reranked]

        # 3. Zero-hit short-circuit: if the vault has nothing to say, don't
        #    ask Claude to answer from empty context — it will hallucinate.
        #    Return an honest "I don't know" with the rewritten search terms
        #    so the caller can see what we looked for.
        if not primary_titles:
            logger.info(
                "Zero vault hits for %r (terms: %s) — returning empty answer",
                body.question[:80],
                rewrite.search_terms[:10],
            )
            searched = ", ".join(rewrite.search_terms[:10]) or "(no terms)"
            return QueryResponse(
                answer=(
                    "I could not find any notes in your vault related to this "
                    f"question. I searched for: {searched}. Try rephrasing, or "
                    "ingest a relevant source first."
                ),
                citations=[],
                model=config.MODEL,
            )

        # 4. 1-hop graph expansion: pull in the direct [[wikilink]] neighbors
        #    of the top primary notes so Claude sees related context, not just
        #    isolated passages. Expansion is capped so a hub note with 30
        #    outgoing links can't flood the prompt.
        expansion_budget = 8
        expanded_titles: list[str] = []
        seen = set(primary_titles)
        for title in primary_titles[:5]:  # only expand the strongest hits
            if expansion_budget <= 0:
                break
            for linked in vault.follow_links(title):
                if linked in seen:
                    continue
                seen.add(linked)
                expanded_titles.append(linked)
                expansion_budget -= 1
                if expansion_budget <= 0:
                    break

        if expanded_titles:
            logger.info(
                "Graph expansion added %d neighbors: %s",
                len(expanded_titles), expanded_titles[:5],
            )

        relevant_notes = primary_titles + expanded_titles

        # 5. Read the matched notes. Primary notes get their own section,
        #    expanded neighbors get a separate section so Claude knows which
        #    hits were direct matches vs linked context.
        primary_contents = []
        for title in primary_titles:
            content = vault.read_note(title)
            if content:
                primary_contents.append(f"## {title}\n{content}")

        expanded_contents = []
        for title in expanded_titles:
            content = vault.read_note(title)
            if content:
                expanded_contents.append(f"## {title}\n{content}")

        note_contents = primary_contents

        # Also include vault index for broader context
        vault_context = vault.get_vault_context()

        # 6. Build prompt
        notes_block = "\n\n---\n\n".join(note_contents)
        expanded_block = (
            "\n\n---\n\n".join(expanded_contents) if expanded_contents else ""
        )

        conversation_context = ""
        if body.context:
            turns = []
            for turn in body.context[-3:]:  # last 3 turns max
                if turn.get("question"):
                    turns.append(f"User: {turn['question']}")
                if turn.get("answer"):
                    turns.append(f"Assistant: {turn['answer']}")
            conversation_context = "\n\n## Prior conversation\n" + "\n".join(turns)

        related_section = (
            f"\n\n## Related Notes (1-hop graph neighbors)\n{expanded_block}"
            if expanded_block else ""
        )

        prompt = f"""You are a grounded knowledge assistant for the user's personal vault.

# Core rules
1. ONLY use facts that appear in the "Relevant Notes" and "Related Notes" sections below. Do NOT use facts from your training data, even if you are confident they are true — this vault is the single source of truth for this user.
2. Cite the supporting note(s) inline for every factual claim using [[Note Title]] syntax. Every non-trivial sentence should have at least one citation.
3. If the notes cover the question only partially, answer the covered parts and explicitly state which parts are not covered. Do not paper over gaps.
4. If the notes contradict each other, surface the contradiction rather than picking one side silently.
5. Prefer citing primary "Relevant Notes" over "Related Notes" — related notes are 1-hop graph neighbors provided as supporting context only.
6. Keep the answer focused on the question. Do not dump whole notes back verbatim; synthesize.

# Section guide
- Vault Index: list of all topics and tags in the vault, for orientation only (do not cite).
- Relevant Notes: primary BM25 matches for the rewritten query.
- Related Notes: 1-hop wikilink neighbors of the top primary matches.

## Vault Index
{vault_context}

## Relevant Notes
{notes_block}{related_section}
{conversation_context}

## Question
{body.question}

Respond with a JSON object, no markdown fences, no prose outside the JSON:
{{"answer": "your answer with inline [[citations]]", "citations": ["Note Title 1", "Note Title 2"]}}
"""

        # 4. Call Claude
        import shutil
        import sys
        claude_bin = shutil.which("claude")
        if not claude_bin:
            venv_claude = Path(sys.executable).parent / "claude"
            if venv_claude.exists():
                claude_bin = str(venv_claude)
        if not claude_bin:
            raise HTTPException(status_code=500, detail="Claude CLI not found")

        cmd = [
            claude_bin, "-p",
            "--output-format", "json",
            "--model", config.MODEL,
            "--no-session-persistence",
            "--permission-mode", "bypassPermissions",
        ]

        try:
            result = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, timeout=120,
            )
            if result.returncode != 0:
                logger.error("Claude query failed: %s", result.stderr)
                raise HTTPException(status_code=500, detail="Query failed")

            # Parse Claude response
            response_data = json.loads(result.stdout)
            raw_text = response_data.get("result", "")

            # Try to extract JSON from response
            json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                answer = parsed.get("answer", raw_text)
                citations = parsed.get("citations", [])
            else:
                answer = raw_text
                citations = [t for t in relevant_notes if f"[[{t}]]" in raw_text]

            return QueryResponse(answer=answer, citations=citations, model=config.MODEL)

        except subprocess.TimeoutExpired:
            raise HTTPException(status_code=504, detail="Query timed out")
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="Failed to parse Claude response")

    # ------------------------------------------------------------------
    # Progress endpoint
    # ------------------------------------------------------------------

    @app.get("/api/progress")
    def get_progress(x_api_key: Optional[str] = Header(default=None)):
        """Return enriched queue with titles, note counts, and vault topics."""
        _require_auth(x_api_key)

        # Build source index from vault
        source_index = {}
        sources_dir = vault.root / "sources"
        if sources_dir.exists():
            for md in sources_dir.glob("*.md"):
                text = md.read_text(encoding="utf-8")
                url = ""
                title = ""
                source_type = ""
                notes = []
                for line in text.split("\n"):
                    m = re.match(r"^source:\s+(.+)$", line)
                    if m:
                        url = m.group(1).strip()
                    m = re.match(r"^source_type:\s+(.+)$", line)
                    if m:
                        source_type = m.group(1).strip()
                    m = re.match(r'^title:\s+"?Source:\s*(.+?)"?\s*$', line)
                    if m:
                        title = m.group(1).strip()
                    m = re.match(r"^- \[\[(.+)\]\]$", line)
                    if m:
                        notes.append(m.group(1))
                if url:
                    source_index[url] = {"title": title, "source_type": source_type, "notes": notes}

        # Read queue with optional columns
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        optional_cols = {}
        for col in ("title", "activity"):
            try:
                conn.execute(f"SELECT {col} FROM queue LIMIT 1")
                optional_cols[col] = True
            except sqlite3.OperationalError:
                optional_cols[col] = False

        extra = "".join(f", {c}" for c, exists in optional_cols.items() if exists)
        cols = "id, url, tags, status, error, created_at" + extra
        queue_items = []
        for row in conn.execute(f"SELECT {cols} FROM queue ORDER BY id"):
            url = row["url"]
            source = source_index.get(url, {})
            tags = json.loads(row["tags"]) if row["tags"] else []
            db_title = row["title"] if optional_cols.get("title") else ""
            activity = row["activity"] if optional_cols.get("activity") else ""

            title = source.get("title", "") or db_title
            if not title:
                if "youtube.com/playlist" in url:
                    title = "YouTube Playlist"
                elif "youtube.com/watch" in url or "youtu.be/" in url:
                    title = "YouTube Video"
                else:
                    from urllib.parse import urlparse
                    parsed = urlparse(url)
                    title = parsed.path.rstrip("/").rsplit("/", 1)[-1] or parsed.hostname or url

            queue_items.append({
                "id": row["id"],
                "url": url,
                "status": row["status"],
                "error": row["error"] or "",
                "title": title,
                "source_type": source.get("source_type", ""),
                "notes_generated": source.get("notes", []),
                "notes_count": len(source.get("notes", [])),
                "tags": tags,
                "created_at": row["created_at"],
                "activity": activity,
            })
        conn.close()

        # Vault topics
        vault_topics = {}
        total_notes = 0
        for topic_info in vault.list_topics().items():
            vault_topics[topic_info[0]] = topic_info[1]
            total_notes += topic_info[1]

        return {"queue": queue_items, "vault_topics": vault_topics, "total_notes": total_notes}

    return app


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    """Start the uvicorn server with a background worker thread."""
    config.setup_logging()
    logger.info("Starting mind-loop-api on %s:%d", config.API_HOST, config.API_PORT)

    app = create_app(db_path=config.DB_PATH, api_key=config.API_KEY)

    # Start background worker thread
    try:
        from mind_loop.worker import Worker
        from mind_collector.fetcher import Fetcher
        from mind_loop.comprehension import ClaudeCodeComprehension
        queue = LinkQueue(db_path=config.DB_PATH)
        vault = Vault(config.VAULT_DIR)
        fetcher = Fetcher()
        comprehension = ClaudeCodeComprehension()
        worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
        worker_thread = threading.Thread(target=worker.run_loop, daemon=True, name="mind-loop-worker")
        worker_thread.start()
        logger.info("Background worker thread started")
    except Exception as e:
        logger.error("Failed to start background worker: %s", e)

    uvicorn.run(app, host=config.API_HOST, port=config.API_PORT)


if __name__ == "__main__":
    main()
