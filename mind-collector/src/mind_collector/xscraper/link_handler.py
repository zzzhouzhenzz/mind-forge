"""Link handler — triage and fetch URLs found in X posts.

Supports three strategies:
- "none": keep URLs in metadata, don't fetch anything
- "basic": use Fetcher.fetch() for each link
- "smart": SmartCrawler for articles, Fetcher for YouTube/PDFs,
           XScraper recursion for X links
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse

import httpx

from mind_collector.fetcher import ContentType, Fetcher, FetchResult

logger = logging.getLogger(__name__)

# Domains that are X/Twitter links (handled via XScraper recursion in smart mode)
_X_DOMAINS = {"x.com", "twitter.com", "www.x.com", "www.twitter.com", "mobile.twitter.com"}

# Link fetch timeout
_LINK_TIMEOUT = 30


def unwrap_tco(url: str) -> str:
    """Follow a t.co redirect to get the real destination URL."""
    parsed = urlparse(url)
    if parsed.hostname != "t.co":
        return url
    try:
        resp = httpx.head(url, follow_redirects=True, timeout=10)
        return str(resp.url)
    except Exception as exc:
        logger.debug("t.co unwrap failed for %s: %s", url, exc)
        return url


class LinkHandler:
    """Fetch linked content from posts according to a strategy."""

    def __init__(self, strategy: str = "basic"):
        if strategy not in ("none", "basic", "smart"):
            raise ValueError(f"Unknown link strategy: {strategy!r}")
        self.strategy = strategy
        self._fetcher = Fetcher()
        self._seen: set[str] = set()

    def reset_seen(self) -> None:
        """Clear the dedup set (call between unrelated scrape sessions)."""
        self._seen.clear()

    def fetch_links(self, urls: list[str]) -> list[FetchResult]:
        """Fetch content for a list of URLs per the configured strategy.

        Returns a list of FetchResults in the same order. Deduplicates
        across calls within the same session (same LinkHandler instance).
        """
        if self.strategy == "none" or not urls:
            return []

        results = []
        for raw_url in urls:
            url = unwrap_tco(raw_url)
            if url in self._seen:
                continue
            self._seen.add(url)

            result = self._fetch_one(url)
            if result:
                results.append(result)

        return results

    def _fetch_one(self, url: str) -> FetchResult | None:
        """Fetch a single URL according to strategy."""
        parsed = urlparse(url)
        host = parsed.hostname or ""

        if self.strategy == "basic":
            return self._fetch_basic(url)

        # strategy == "smart"
        if host in _X_DOMAINS:
            return self._fetch_x_link(url)

        content_type = Fetcher.detect_type(url)
        if content_type in (ContentType.YOUTUBE, ContentType.PDF):
            return self._fetch_basic(url)
        if content_type == ContentType.UNSUPPORTED:
            return None

        # Article — use SmartCrawler
        return self._fetch_smart(url)

    def _fetch_basic(self, url: str) -> FetchResult | None:
        """Fetch via the standard Fetcher pipeline."""
        try:
            result = self._fetcher.fetch(url)
            if not result.success:
                logger.debug("Link fetch failed for %s: %s", url, result.error)
            return result
        except Exception as exc:
            logger.warning("Link fetch error for %s: %s", url, exc)
            return FetchResult(success=False, error=str(exc))

    def _fetch_smart(self, url: str) -> FetchResult | None:
        """Fetch via SmartCrawler for multi-page article extraction."""
        try:
            from mind_collector.crawler import SmartCrawler
            crawler = SmartCrawler()
            result = crawler.crawl(url)
            if result and result.get("text"):
                return FetchResult(
                    success=True,
                    text=result["text"],
                    title=result.get("title", ""),
                    source_type="crawled_article",
                )
            # Fall back to basic if smart crawl returned nothing
            return self._fetch_basic(url)
        except Exception as exc:
            logger.warning("SmartCrawler failed for %s: %s — falling back to basic", url, exc)
            return self._fetch_basic(url)

    def _fetch_x_link(self, url: str) -> FetchResult | None:
        """Fetch another X post/profile via XScraper recursion."""
        try:
            # Import here to avoid circular import (xscraper → link_handler → xscraper)
            from mind_collector.xscraper.scraper import XScraper
            scraper = XScraper(link_strategy="none", headless=True)
            result = scraper.scrape(url, max_posts=5)
            return result.to_fetch_result()
        except Exception as exc:
            logger.warning("XScraper recursion failed for %s: %s", url, exc)
            return FetchResult(success=False, error=str(exc), source_type="x_post")
