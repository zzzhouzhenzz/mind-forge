"""SQLite-backed link queue for processing."""

import sqlite3
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta

from mind_loop.models import QueueItem, QueueStatus
from mind_loop import config


class LinkQueue:
    """SQLite-backed queue for links with duplicate detection and status tracking."""

    def __init__(self, db_path: Path):
        """Initialize queue with database path.

        Creates the database and table on first use.
        """
        self.db_path = Path(db_path)
        self._init_db()

    def _init_db(self):
        """Create database and table if not exists."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    tags TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT '',
                    activity TEXT NOT NULL DEFAULT ''
                )
            """)
            # Migrate: add columns if missing (existing DBs)
            for col, typedef in [("title", "TEXT NOT NULL DEFAULT ''"), ("activity", "TEXT NOT NULL DEFAULT ''")]:
                try:
                    conn.execute(f"ALTER TABLE queue ADD COLUMN {col} {typedef}")
                except sqlite3.OperationalError:
                    pass  # Column already exists
            conn.commit()

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, url: str, tags: list[str] | None = None, title: str = "") -> QueueItem | None:
        """Add a link to the queue with duplicate detection.

        Returns None if URL is duplicate within dedup window.
        """
        if not url:
            raise ValueError("URL cannot be empty")

        if tags is None:
            tags = []

        # Check for duplicate within dedup window
        cutoff_time = (
            datetime.now(timezone.utc) -
            timedelta(minutes=config.URL_DEDUP_WINDOW_MINUTES)
        ).isoformat()

        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Check for duplicate
            cursor.execute(
                "SELECT id FROM queue WHERE url = ? AND created_at > ?",
                (url, cutoff_time)
            )
            if cursor.fetchone():
                return None  # Duplicate found

            # Insert new item
            now = datetime.now(timezone.utc).isoformat()
            tags_json = json.dumps(tags)
            cursor.execute(
                """INSERT INTO queue (url, tags, status, error, created_at, title)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (url, tags_json, QueueStatus.PENDING.value, "", now, title)
            )
            conn.commit()
            item_id = cursor.lastrowid

        # Return the created item
        return QueueItem(
            id=item_id,
            url=url,
            tags=tags,
            status=QueueStatus.PENDING,
            error="",
            created_at=now
        )

    def next_pending(self) -> QueueItem | None:
        """Get next pending item and mark it as processing.

        Atomic operation: selects and updates in transaction.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Get oldest pending item
            cursor.execute(
                """SELECT id, url, tags, status, error, created_at
                   FROM queue WHERE status = ? ORDER BY created_at LIMIT 1""",
                (QueueStatus.PENDING.value,)
            )
            row = cursor.fetchone()
            if not row:
                return None

            item_id = row["id"]

            # Update to processing
            cursor.execute(
                "UPDATE queue SET status = ? WHERE id = ?",
                (QueueStatus.PROCESSING.value, item_id)
            )
            conn.commit()

        # Return the updated item
        return QueueItem(
            id=row["id"],
            url=row["url"],
            tags=json.loads(row["tags"]),
            status=QueueStatus.PROCESSING,
            error=row["error"],
            created_at=row["created_at"]
        )

    def mark_done(self, item_id: int):
        """Mark item as done."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE queue SET status = ? WHERE id = ?",
                (QueueStatus.DONE.value, item_id)
            )
            conn.commit()

    def update_activity(self, item_id: int, activity: str):
        """Update the activity message for a queue item (shown in frontend)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE queue SET activity = ? WHERE id = ?",
                (activity, item_id)
            )
            conn.commit()

    def mark_failed(self, item_id: int, error: str = ""):
        """Mark item as failed with optional error message."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE queue SET status = ?, error = ? WHERE id = ?",
                (QueueStatus.FAILED.value, error, item_id)
            )
            conn.commit()

    def get(self, item_id: int) -> QueueItem | None:
        """Fetch item by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT id, url, tags, status, error, created_at
                   FROM queue WHERE id = ?""",
                (item_id,)
            )
            row = cursor.fetchone()
            if not row:
                return None

        return QueueItem(
            id=row["id"],
            url=row["url"],
            tags=json.loads(row["tags"]),
            status=QueueStatus(row["status"]),
            error=row["error"],
            created_at=row["created_at"]
        )

    def list_all(self) -> list[QueueItem]:
        """Get all items in queue."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT id, url, tags, status, error, created_at
                   FROM queue ORDER BY created_at"""
            )
            rows = cursor.fetchall()

        return [
            QueueItem(
                id=row["id"],
                url=row["url"],
                tags=json.loads(row["tags"]),
                status=QueueStatus(row["status"]),
                error=row["error"],
                created_at=row["created_at"]
            )
            for row in rows
        ]

    def list_by_status(self, status: QueueStatus) -> list[QueueItem]:
        """Get all items with given status."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """SELECT id, url, tags, status, error, created_at
                   FROM queue WHERE status = ? ORDER BY created_at""",
                (status.value,)
            )
            rows = cursor.fetchall()

        return [
            QueueItem(
                id=row["id"],
                url=row["url"],
                tags=json.loads(row["tags"]),
                status=QueueStatus(row["status"]),
                error=row["error"],
                created_at=row["created_at"]
            )
            for row in rows
        ]
