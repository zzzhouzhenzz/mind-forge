"""mind-collector configuration."""

import os
from pathlib import Path

COLLECTOR_DIR = Path.home() / ".mind-collector"

# Content limits
MAX_CONTENT_LENGTH = 100_000  # characters

# Retry config
FETCH_RETRIES = 3
FETCH_RETRY_BACKOFF = 2.0  # seconds, exponential
