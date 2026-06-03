#!/usr/bin/env python3
"""Tiny progress dashboard server — reads queue DB and vault, serves JSON + static HTML."""

import json
import re
import sqlite3
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from mind_loop import config

VAULT_DIR = config.VAULT_DIR
DB_PATH = config.DB_PATH


def _build_source_index():
    """Scan vault sources/ to build url -> {title, source_type, notes} mapping."""
    sources_dir = VAULT_DIR / "sources"
    index = {}
    if not sources_dir.exists():
        return index
    for md in sources_dir.glob("*.md"):
        text = md.read_text()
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
            index[url] = {"title": title, "source_type": source_type, "notes": notes}
    return index


def get_progress():
    queue = []
    source_index = _build_source_index()

    if DB_PATH.exists():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        # Read title column (may not exist in old DBs)
        try:
            conn.execute("SELECT title FROM queue LIMIT 1")
            has_title_col = True
        except sqlite3.OperationalError:
            has_title_col = False

        cols = "id, url, tags, status, error, created_at" + (", title" if has_title_col else "")
        for row in conn.execute(f"SELECT {cols} FROM queue ORDER BY id"):
            url = row["url"]
            source = source_index.get(url, {})
            tags = json.loads(row["tags"]) if row["tags"] else []
            db_title = row["title"] if has_title_col else ""

            # Title priority: vault source > DB title > URL-derived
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

            queue.append({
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
            })
        conn.close()

    vault_topics = {}
    total_notes = 0
    if VAULT_DIR.exists():
        for md in VAULT_DIR.rglob("*.md"):
            if md.parent.name in ("_index", "sources") or md.parent == VAULT_DIR:
                continue
            topic = md.parent.name
            vault_topics[topic] = vault_topics.get(topic, 0) + 1
            total_notes += 1

    return {"queue": queue, "vault_topics": vault_topics, "total_notes": total_notes}


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/progress":
            data = get_progress()
            body = json.dumps(data).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", len(body))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/" or self.path == "/index.html":
            self.path = "/progress.html"
            super().do_GET()
        else:
            super().do_GET()

    def log_message(self, format, *args):
        pass  # Silence request logs


if __name__ == "__main__":
    port = 8585
    server = HTTPServer(("0.0.0.0", port), Handler)
    print(f"Progress dashboard: http://localhost:{port}")
    print(f"Watching DB: {DB_PATH}")
    print(f"Watching vault: {VAULT_DIR}")
    server.serve_forever()
