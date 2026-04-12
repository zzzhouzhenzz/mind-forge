"""Data models for scraped X/Twitter content."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from mind_collector.fetcher import FetchResult


@dataclass
class XPost:
    """A single X/Twitter post."""

    post_id: str
    author: str  # @handle without the @
    display_name: str
    text: str
    timestamp: datetime | None
    url: str
    media_urls: list[str] = field(default_factory=list)
    linked_urls: list[str] = field(default_factory=list)
    quote_post: XPost | None = None
    reply_to: str | None = None
    metrics: dict = field(default_factory=dict)
    linked_content: list[FetchResult] = field(default_factory=list)

    def to_fetch_result(self) -> FetchResult:
        parts = []
        ts = self.timestamp.isoformat() if self.timestamp else "unknown"
        parts.append(f"@{self.author} ({self.display_name}) — {ts}")
        parts.append(self.text)
        if self.quote_post:
            parts.append(f"\n> Quoted @{self.quote_post.author}: {self.quote_post.text}")
        if self.media_urls:
            parts.append("\nMedia: " + ", ".join(self.media_urls))
        if self.linked_urls:
            parts.append("\nLinks: " + ", ".join(self.linked_urls))
        for lc in self.linked_content:
            if lc.success and lc.text:
                parts.append(f"\n--- Linked content: {lc.title or '(untitled)'} ---")
                parts.append(lc.text[:5000])
        return FetchResult(
            success=True,
            text="\n".join(parts),
            title=f"@{self.author}: {self.text[:80]}",
            source_type="x_post",
        )


@dataclass
class XThread:
    """An ordered list of posts by the same author forming a thread."""

    posts: list[XPost]
    author: str

    def to_fetch_result(self) -> FetchResult:
        parts = []
        parts.append(f"Thread by @{self.author} ({len(self.posts)} posts)")
        parts.append("=" * 40)
        for i, post in enumerate(self.posts, 1):
            ts = post.timestamp.isoformat() if post.timestamp else "unknown"
            parts.append(f"\n[{i}/{len(self.posts)}] {ts}")
            parts.append(post.text)
            if post.quote_post:
                parts.append(f"> Quoted @{post.quote_post.author}: {post.quote_post.text}")
            if post.media_urls:
                parts.append("Media: " + ", ".join(post.media_urls))
            if post.linked_urls:
                parts.append("Links: " + ", ".join(post.linked_urls))
            for lc in post.linked_content:
                if lc.success and lc.text:
                    parts.append(f"--- Linked: {lc.title or '(untitled)'} ---")
                    parts.append(lc.text[:5000])
        return FetchResult(
            success=True,
            text="\n".join(parts),
            title=f"Thread by @{self.author}",
            source_type="x_thread",
        )


@dataclass
class XProfile:
    """Result of a profile scrape — bio + collected posts."""

    handle: str
    display_name: str
    bio: str
    posts: list[XPost]
    scraped_at: datetime

    def to_fetch_result(self) -> FetchResult:
        parts = []
        parts.append(f"@{self.handle} ({self.display_name})")
        if self.bio:
            parts.append(f"Bio: {self.bio}")
        parts.append(f"Scraped: {self.scraped_at.isoformat()}")
        parts.append(f"Posts collected: {len(self.posts)}")
        parts.append("=" * 40)
        for post in self.posts:
            ts = post.timestamp.isoformat() if post.timestamp else "unknown"
            parts.append(f"\n--- {ts} ---")
            parts.append(post.text)
            if post.quote_post:
                parts.append(f"> Quoted @{post.quote_post.author}: {post.quote_post.text}")
            if post.media_urls:
                parts.append("Media: " + ", ".join(post.media_urls))
            if post.linked_urls:
                parts.append("Links: " + ", ".join(post.linked_urls))
            for lc in post.linked_content:
                if lc.success and lc.text:
                    parts.append(f"--- Linked: {lc.title or '(untitled)'} ---")
                    parts.append(lc.text[:5000])
        return FetchResult(
            success=True,
            text="\n".join(parts),
            title=f"@{self.handle} — {len(self.posts)} posts",
            source_type="x_profile",
        )
