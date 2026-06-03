"""mind-loop configuration — paths, constants, defaults."""

import logging
import os
from pathlib import Path

from mind_vault.config import VAULT_DIR

LOOP_DIR = Path.home() / ".mind-loop"
LOG_DIR = LOOP_DIR / "logs"
DB_PATH = LOOP_DIR / "loop.db"

API_HOST = "0.0.0.0"
API_PORT = 8484
API_KEY = os.environ.get("MIND_LOOP_API_KEY", os.environ.get("SIFTER_API_KEY", ""))
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Claude model for comprehension and main query generation
MODEL = "claude-opus-4-6"

# Mid-tier model used for pre-retrieval query rewriting. Runs on every
# /api/query call — sonnet gives better synonym expansion and entity
# extraction than haiku, at a small latency cost.
QUERY_REWRITE_MODEL = "sonnet"

# Cross-encoder reranker model. Set to None to disable reranking and
# serve hybrid-search results directly. The default MS-MARCO MiniLM
# model is ~90MB and runs in ~20ms per query/doc pair on CPU.
RERANKER_MODEL: str | None = os.environ.get(
    "MIND_LOOP_RERANKER_MODEL",
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
) or None

# How many candidates to pass into the reranker, and how many to keep.
RERANKER_CANDIDATES = 50
RERANKER_TOP_K = 12

# Rate limiting
RATE_LIMIT_PER_MINUTE = 10
URL_DEDUP_WINDOW_MINUTES = 10

# Retry config
CLAUDE_RETRIES = 2


def setup_logging():
    """Configure file-based logging to ~/.mind-loop/logs/."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        handlers=[
            logging.FileHandler(LOG_DIR / "mind-loop.log"),
            logging.StreamHandler(),
        ],
    )
