"""XScraper — core Playwright-based X/Twitter scraper.

Auto-detects URL type (profile, single post, thread) and dispatches
to the appropriate scraping strategy. Uses headless Chromium via
Playwright for JavaScript rendering, infinite scroll, and "See more"
expansion.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from mind_collector.fetcher import FetchResult
from mind_collector.xscraper.link_handler import LinkHandler
from mind_collector.xscraper.models import XPost, XProfile, XThread
from mind_collector.xscraper.parser import parse_profile_header, parse_tweet
from mind_collector.xscraper.session import (
    clear_session,
    get_state_path,
    has_session,
    login as _do_login,
)

logger = logging.getLogger(__name__)

# URL patterns
_X_DOMAINS = {"x.com", "twitter.com", "www.x.com", "www.twitter.com", "mobile.twitter.com"}
_STATUS_RE = re.compile(r"/(\w+)/status/(\d+)")


class XScraper:
    """Scrape X/Twitter profiles, posts, and threads."""

    def __init__(
        self,
        link_strategy: str = "basic",
        headless: bool = True,
        scroll_delay: float = 1.5,
        page_timeout: int = 30000,
    ):
        self.link_strategy = link_strategy
        self.headless = headless
        self.scroll_delay = scroll_delay
        self.page_timeout = page_timeout
        self._link_handler = LinkHandler(strategy=link_strategy)

    @staticmethod
    def can_handle(url: str) -> bool:
        """Check if this URL is an X/Twitter URL we can scrape."""
        parsed = urlparse(url)
        host = parsed.hostname or ""
        return host in _X_DOMAINS

    @staticmethod
    def detect_url_type(url: str) -> str:
        """Classify an X URL as 'profile', 'post', or 'unknown'."""
        parsed = urlparse(url)
        path = parsed.path.rstrip("/")

        if _STATUS_RE.search(path):
            return "post"

        # Profile: /username (no further path segments besides optional trailing slash)
        parts = [p for p in path.split("/") if p]
        if len(parts) == 1 and not parts[0].startswith("i/"):
            return "profile"

        return "unknown"

    def scrape(
        self,
        url: str,
        max_posts: int = 50,
        since: datetime | None = None,
    ) -> XProfile | XThread | XPost:
        """Auto-detect URL type and scrape accordingly.

        Args:
            url: X/Twitter URL (profile or post).
            max_posts: Max posts to collect (profile scrape).
            since: Stop scrolling when posts older than this are seen.

        Returns:
            XProfile, XThread, or XPost depending on URL type.

        Raises:
            RuntimeError on unrecoverable errors (login required, etc).
        """
        url_type = self.detect_url_type(url)
        logger.info("Scraping X URL %s (type=%s, max_posts=%d)", url, url_type, max_posts)

        if url_type == "profile":
            return self._scrape_profile(url, max_posts, since)
        elif url_type == "post":
            return self._scrape_post(url)
        else:
            raise ValueError(f"Cannot determine X URL type for: {url}")

    @staticmethod
    def login() -> None:
        """Launch a visible browser for manual X login.

        After login completes, session is saved to
        ~/.mind-collector/x-session/state.json and reused automatically.
        """
        _do_login()

    @staticmethod
    def has_session() -> bool:
        """Check if a saved X login session exists."""
        return has_session()

    @staticmethod
    def clear_session() -> None:
        """Delete the saved X session."""
        clear_session()

    def _launch_page(self):
        """Create a Playwright browser + page. Caller must close browser.

        If a saved session exists, loads it into the browser context so
        X sees a logged-in user. Otherwise starts anonymous.
        """
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=self.headless)

        state_path = get_state_path()
        context_kwargs = dict(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        if state_path:
            context_kwargs["storage_state"] = str(state_path)
            logger.info("Loading saved X session from %s", state_path)

        context = browser.new_context(**context_kwargs)
        page = context.new_page()
        return pw, browser, page

    def _check_login_wall(self, page) -> bool:
        """Check if X is demanding login. Returns True if blocked."""
        url = page.url
        if "/login" in url or "/i/flow/login" in url:
            return True
        # Check for the login prompt overlay
        login_btn = page.query_selector('[data-testid="loginButton"]')
        return login_btn is not None

    def _scrape_profile(
        self,
        url: str,
        max_posts: int,
        since: datetime | None,
    ) -> XProfile:
        pw, browser, page = self._launch_page()
        try:
            page.goto(url, timeout=self.page_timeout, wait_until="domcontentloaded")

            # Wait for tweets or detect login wall
            try:
                page.wait_for_selector(
                    '[data-testid="tweet"]', timeout=15000,
                )
            except Exception:
                if self._check_login_wall(page):
                    raise RuntimeError(
                        "X requires authentication for this content. "
                        "Run XScraper.login() to save a session."
                    )
                raise RuntimeError(f"No tweets found on {url} — page may require login or be empty.")

            # Parse profile header
            header = parse_profile_header(page)

            # Scroll and collect posts
            posts = self._scroll_and_collect(page, max_posts, since)

            # Fetch linked content
            self._link_handler.reset_seen()
            for post in posts:
                if post.linked_urls:
                    post.linked_content = self._link_handler.fetch_links(post.linked_urls)

            return XProfile(
                handle=header.get("handle", ""),
                display_name=header.get("display_name", ""),
                bio=header.get("bio", ""),
                posts=posts,
                scraped_at=datetime.now(timezone.utc),
            )
        finally:
            browser.close()
            pw.stop()

    def _scrape_post(self, url: str) -> XThread | XPost:
        pw, browser, page = self._launch_page()
        try:
            page.goto(url, timeout=self.page_timeout, wait_until="domcontentloaded")

            try:
                page.wait_for_selector(
                    '[data-testid="tweet"]', timeout=15000,
                )
            except Exception:
                if self._check_login_wall(page):
                    raise RuntimeError(
                        "X requires authentication for this content. "
                        "Run XScraper.login() to save a session."
                    )
                raise RuntimeError(f"Could not load post at {url}")

            # Click "Show more" on truncated posts
            self._expand_show_more(page)

            # Collect all tweet elements on the page
            tweet_els = page.query_selector_all('[data-testid="tweet"]')
            posts: list[XPost] = []
            for el in tweet_els:
                post = parse_tweet(page.locator('[data-testid="tweet"]').nth(
                    tweet_els.index(el)
                ), page)
                if post:
                    posts.append(post)

            if not posts:
                raise RuntimeError(f"No parseable tweets found at {url}")

            # Detect thread: consecutive posts by the same author
            main_author = posts[0].author
            thread_posts = [p for p in posts if p.author == main_author]

            # Fetch linked content
            self._link_handler.reset_seen()
            for post in thread_posts:
                if post.linked_urls:
                    post.linked_content = self._link_handler.fetch_links(post.linked_urls)

            if len(thread_posts) > 1:
                return XThread(posts=thread_posts, author=main_author)
            return thread_posts[0]

        finally:
            browser.close()
            pw.stop()

    def _scroll_and_collect(
        self,
        page,
        max_posts: int,
        since: datetime | None,
    ) -> list[XPost]:
        """Infinite-scroll a profile/timeline collecting posts."""
        collected: dict[str, XPost] = {}  # post_id → XPost (dedup)
        stale_count = 0
        max_stale = 3  # stop after 3 scrolls with no new posts

        while len(collected) < max_posts and stale_count < max_stale:
            # Expand any "Show more" buttons
            self._expand_show_more(page)

            # Parse visible tweets
            tweet_els = page.query_selector_all('[data-testid="tweet"]')
            new_this_round = 0

            for idx in range(len(tweet_els)):
                if len(collected) >= max_posts:
                    break
                locator = page.locator('[data-testid="tweet"]').nth(idx)
                post = parse_tweet(locator, page)
                if not post or not post.post_id:
                    continue
                if post.post_id in collected:
                    continue

                # Check time bound
                if since and post.timestamp and post.timestamp < since:
                    logger.info("Reached time bound at %s — stopping scroll", post.timestamp)
                    return list(collected.values())

                collected[post.post_id] = post
                new_this_round += 1

            if new_this_round == 0:
                stale_count += 1
            else:
                stale_count = 0

            # Scroll down
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(self.scroll_delay)

        logger.info("Collected %d posts", len(collected))
        return list(collected.values())

    def _expand_show_more(self, page) -> None:
        """Click all 'Show more' / 'See more' buttons on visible tweets."""
        try:
            buttons = page.query_selector_all(
                '[data-testid="tweet-text-show-more-link"]'
            )
            for btn in buttons:
                try:
                    btn.click(timeout=2000)
                    time.sleep(0.3)
                except Exception:
                    pass
        except Exception:
            pass


def scrape_to_fetch_result(
    url: str,
    link_strategy: str = "basic",
    headless: bool = True,
    max_posts: int = 50,
    since: datetime | None = None,
) -> FetchResult:
    """Convenience function: scrape and return a FetchResult directly."""
    try:
        scraper = XScraper(link_strategy=link_strategy, headless=headless)
        result = scraper.scrape(url, max_posts=max_posts, since=since)
        return result.to_fetch_result()
    except Exception as exc:
        logger.error("XScraper failed for %s: %s", url, exc)
        return FetchResult(
            success=False,
            error=str(exc),
            source_type="x_post",
        )
