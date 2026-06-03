"""DOM parser for X/Twitter posts.

Extracts structured XPost data from tweet article elements. Works
with both live Playwright Locators and serialized HTML (for tests).

X uses ``data-testid`` attributes on key elements which are more
stable than CSS class names (those are obfuscated and change often).
"""

from __future__ import annotations

import logging
import re
from datetime import datetime
from urllib.parse import urlparse

from playwright.sync_api import Locator, Page

from mind_collector.xscraper.models import XPost

logger = logging.getLogger(__name__)


def parse_tweet(tweet: Locator, page: Page) -> XPost | None:
    """Extract an XPost from a tweet article Locator.

    Returns None if the element can't be parsed (deleted, loading, etc).
    """
    try:
        return _do_parse(tweet, page)
    except Exception as exc:
        logger.warning("Failed to parse tweet element: %s", exc)
        return None


def _do_parse(tweet: Locator, page: Page) -> XPost | None:
    data = tweet.evaluate("""(el) => {
        // Text content
        const textEl = el.querySelector('[data-testid="tweetText"]');
        const text = textEl ? textEl.innerText : '';

        // User-Name block: "Display Name\\n@handle\\n·\\nDate"
        const nameEl = el.querySelector('[data-testid="User-Name"]');
        const nameParts = nameEl ? nameEl.innerText.split('\\n') : [];

        // Timestamp
        const timeEl = el.querySelector('time');
        const datetime = timeEl ? timeEl.getAttribute('datetime') : null;

        // Links in tweet text (external URLs, hashtags, mentions)
        const links = [];
        if (textEl) {
            textEl.querySelectorAll('a').forEach(a => {
                links.push({href: a.href, text: a.innerText});
            });
        }

        // Permalink — first link containing /status/
        const statusLinks = el.querySelectorAll('a[href*="/status/"]');
        let permalink = '';
        for (const a of statusLinks) {
            // Skip links inside quoted tweets
            const inQuote = a.closest('[data-testid="tweet"]') !== el;
            if (!inQuote) {
                permalink = a.href;
                break;
            }
        }

        // Images
        const images = [];
        el.querySelectorAll('[data-testid="tweetPhoto"] img').forEach(img => {
            if (img.src && !img.src.includes('profile_images')) {
                images.push(img.src);
            }
        });

        // Videos (poster frames)
        el.querySelectorAll('video').forEach(vid => {
            if (vid.poster) images.push(vid.poster);
        });

        // Metrics
        const metrics = {};
        for (const testId of ['reply', 'retweet', 'like']) {
            const btn = el.querySelector('[data-testid="' + testId + '"]');
            if (btn) {
                const label = btn.getAttribute('aria-label') || '';
                metrics[testId] = label;
            }
        }
        // Views
        const viewEl = el.querySelector('a[href*="/analytics"]');
        if (viewEl) {
            metrics['views'] = viewEl.getAttribute('aria-label') || viewEl.innerText || '';
        }

        // Quote tweet
        let quoteData = null;
        const innerTweets = el.querySelectorAll('[data-testid="tweet"]');
        if (innerTweets.length > 0) {
            const qt = innerTweets[0];
            const qtText = qt.querySelector('[data-testid="tweetText"]');
            const qtName = qt.querySelector('[data-testid="User-Name"]');
            const qtNameParts = qtName ? qtName.innerText.split('\\n') : [];
            quoteData = {
                text: qtText ? qtText.innerText : '',
                nameParts: qtNameParts,
            };
        }

        return {
            text, nameParts, datetime, links, permalink,
            images, metrics, quoteData,
        };
    }""")

    if not data:
        return None

    # Parse the User-Name block: ["Display Name", "@handle", "·", "Date"]
    name_parts = data.get("nameParts", [])
    display_name = name_parts[0] if len(name_parts) > 0 else ""
    handle = ""
    for part in name_parts:
        part = part.strip()
        if part.startswith("@"):
            handle = part[1:]
            break

    # Post ID from permalink
    permalink = data.get("permalink", "")
    post_id = ""
    if "/status/" in permalink:
        post_id = permalink.split("/status/")[-1].split("/")[0].split("?")[0]

    # Timestamp
    timestamp = None
    dt_str = data.get("datetime")
    if dt_str:
        try:
            timestamp = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        except ValueError:
            pass

    # External links (filter out x.com internal links)
    linked_urls = []
    for link in data.get("links", []):
        href = link.get("href", "")
        if not href:
            continue
        parsed = urlparse(href)
        host = parsed.hostname or ""
        # t.co links are external links shortened by X
        if host == "t.co" or host not in ("x.com", "twitter.com", ""):
            linked_urls.append(href)

    # Metrics parsing: "3552 Likes. Like" → {"likes": 3552}
    metrics = _parse_metrics(data.get("metrics", {}))

    # Quote tweet
    quote_post = None
    qd = data.get("quoteData")
    if qd and qd.get("text"):
        qt_parts = qd.get("nameParts", [])
        qt_display = qt_parts[0] if len(qt_parts) > 0 else ""
        qt_handle = ""
        for part in qt_parts:
            part = part.strip()
            if part.startswith("@"):
                qt_handle = part[1:]
                break
        quote_post = XPost(
            post_id="",
            author=qt_handle,
            display_name=qt_display,
            text=qd["text"],
            timestamp=None,
            url="",
        )

    return XPost(
        post_id=post_id,
        author=handle,
        display_name=display_name,
        text=data.get("text", ""),
        timestamp=timestamp,
        url=permalink or f"https://x.com/{handle}/status/{post_id}" if post_id else "",
        media_urls=data.get("images", []),
        linked_urls=linked_urls,
        quote_post=quote_post,
        metrics=metrics,
    )


def parse_profile_header(page: Page) -> dict:
    """Extract profile metadata from the page header."""
    data = page.evaluate("""() => {
        const bio = document.querySelector('[data-testid="UserDescription"]');
        const name = document.querySelector('[data-testid="UserName"]');
        const nameParts = name ? name.innerText.split('\\n') : [];
        return {
            bio: bio ? bio.innerText : '',
            nameParts: nameParts,
        };
    }""")
    name_parts = data.get("nameParts", [])
    display_name = name_parts[0] if len(name_parts) > 0 else ""
    handle = ""
    for part in name_parts:
        part = part.strip()
        if part.startswith("@"):
            handle = part[1:]
            break
    return {
        "display_name": display_name,
        "handle": handle,
        "bio": data.get("bio", ""),
    }


_METRIC_RE = re.compile(r"([\d,.]+)\s+(\w+)")


def _parse_metrics(raw: dict) -> dict:
    """Parse aria-label strings like '3552 Likes. Like' into {likes: 3552}."""
    metrics = {}
    for key, label in raw.items():
        m = _METRIC_RE.search(label)
        if m:
            try:
                value = int(m.group(1).replace(",", ""))
                name = m.group(2).lower().rstrip("s")
                if name == "replie":
                    name = "reply"
                elif name == "repost":
                    name = "repost"
                metrics[name] = value
            except ValueError:
                pass
    return metrics
