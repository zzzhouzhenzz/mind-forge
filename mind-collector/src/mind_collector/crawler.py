"""LLM-driven smart crawler — analyzes a site and decides what to crawl."""

import json
import logging
import re
import shutil
import subprocess
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from mind_collector import config

logger = logging.getLogger(__name__)

CRAWL_PLAN_PROMPT = """\
You are a web crawler strategist. Given a landing page's content and its outgoing links, \
decide which pages are worth crawling to extract all the useful knowledge from this site.

Your goal: identify pages that contain substantive content (articles, guides, documentation, \
about pages, research, courses, blog posts). Skip navigation-only pages, login pages, \
social media links (twitter, instagram, etc.), duplicate/paginated versions of the same content, \
and purely promotional pages.

Cross-domain links ARE allowed if they point to substantive content by the same author or \
closely related to the site's topic (e.g., a personal site linking to their blog posts on \
another platform). Use your judgment — follow links that lead to real knowledge.

Return ONLY valid JSON — no markdown fences, no prose:

{
  "strategy": "<brief description of what this site is and your crawl approach>",
  "urls": ["<url1>", "<url2>", ...],
  "reason": "<why these pages were selected>"
}

Rules:
- Maximum 20 URLs (pick the most valuable if there are more).
- Include the landing page URL itself if it has substantive content.
- If the site is a single-page site with no useful sub-pages, return just the landing page URL.
- Prefer content-rich pages (blog posts, articles, documentation) over index/listing pages.
- Cross-domain is fine for substantive content. Skip social media, generic external sites.
"""


class SmartCrawler:
    """Fetches a site intelligently by asking an LLM what to crawl."""

    def __init__(self, max_pages: int = 20):
        self.max_pages = max_pages
        self._claude_path = shutil.which("claude")
        if not self._claude_path:
            raise RuntimeError("claude CLI not found in PATH")

    def crawl(self, url: str) -> dict:
        """Smart-crawl a website. Returns dict with combined text and metadata.

        Returns:
            {
                "text": "<combined content from all pages>",
                "title": "<site title>",
                "pages_crawled": int,
                "strategy": "<LLM's crawl strategy description>",
            }
        """
        # Step 1: Fetch landing page and extract links
        logger.info("Smart crawl: fetching landing page %s", url)
        landing_html, landing_text, title = self._fetch_page(url)
        if not landing_html:
            raise RuntimeError(f"Failed to fetch landing page: {url}")

        links = self._extract_links(landing_html, url)
        logger.info("Smart crawl: found %d links on landing page", len(links))

        # Step 2: Ask LLM for crawl plan
        plan = self._get_crawl_plan(url, landing_text, links)
        urls_to_crawl = plan.get("urls", [url])
        strategy = plan.get("strategy", "single page")
        logger.info("Smart crawl strategy: %s (%d URLs)", strategy, len(urls_to_crawl))

        # Step 3: Fetch all planned pages
        all_content = []

        for page_url in urls_to_crawl[:self.max_pages]:
            if page_url == url:
                # Already have landing page
                if landing_text:
                    all_content.append(f"# {title or url}\n\n{landing_text}")
                continue

            logger.info("Smart crawl: fetching %s", page_url)
            try:
                _, page_text, page_title = self._fetch_page(page_url)
                if page_text and len(page_text.strip()) > 100:
                    all_content.append(f"# {page_title or page_url}\n\n{page_text}")
            except Exception as e:
                logger.warning("Smart crawl: failed to fetch %s: %s", page_url, e)

        combined = "\n\n---\n\n".join(all_content) if all_content else landing_text

        return {
            "text": combined,
            "title": title,
            "pages_crawled": len(all_content),
            "strategy": strategy,
        }

    def _fetch_page(self, url: str) -> tuple[str, str, str]:
        """Fetch a single page. Returns (html, extracted_text, title)."""
        try:
            response = httpx.get(url, follow_redirects=True, timeout=15, headers={
                "User-Agent": "Mozilla/5.0 (compatible; KnowledgeSifter/1.0)"
            })
            response.raise_for_status()
            html = response.text
        except Exception as e:
            logger.warning("Failed to fetch %s: %s", url, e)
            return "", "", ""

        import trafilatura
        text = trafilatura.extract(html) or ""

        if not text:
            soup = BeautifulSoup(html, "html.parser")
            paragraphs = soup.find_all("p")
            text = "\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))

        soup = BeautifulSoup(html, "html.parser")
        title_tag = soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        return html, text, title

    def _extract_links(self, html: str, base_url: str) -> list[dict]:
        """Extract all links from HTML (same-domain and cross-domain)."""
        soup = BeautifulSoup(html, "html.parser")
        base_domain = urlparse(base_url).netloc
        seen = set()
        links = []

        for a in soup.find_all("a", href=True):
            href = a["href"]
            full_url = urljoin(base_url, href)
            parsed = urlparse(full_url)

            # Skip non-http, fragments-only, mailto, etc.
            if parsed.scheme not in ("http", "https"):
                continue
            clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if clean in seen:
                continue
            seen.add(clean)

            # Include link text and whether it's same-domain for LLM context
            text = a.get_text(strip=True)[:80]
            domain_tag = "" if parsed.netloc == base_domain else f" [{parsed.netloc}]"
            links.append({"url": clean, "text": f"{text}{domain_tag}"})

        return links

    def _get_crawl_plan(self, url: str, page_text: str, links: list[dict]) -> dict:
        """Ask LLM which pages to crawl."""
        # Truncate page text for the planning prompt
        truncated_text = page_text[:3000] if page_text else "(empty page)"

        # Format links
        links_text = "\n".join(
            f"- {link['url']} — {link['text']}" for link in links[:100]
        )
        if not links_text:
            links_text = "(no links found)"

        prompt = f"""{CRAWL_PLAN_PROMPT}

## Landing Page URL
{url}

## Landing Page Content (truncated)
{truncated_text}

## Links Found on Page
{links_text}
"""

        cmd = [
            self._claude_path, "-p",
            "--model", "haiku",
            "--output-format", "json",
            "--permission-mode", "bypassPermissions",
            "--no-session-persistence",
        ]

        try:
            result = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, timeout=60,
            )
            if result.returncode != 0:
                logger.error("Crawl plan LLM call failed: %s", result.stderr[:300])
                return {"urls": [url], "strategy": "fallback to single page"}

            outer = json.loads(result.stdout)
            raw_text = outer.get("result", "")

            # Extract JSON from response
            json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            if json_match:
                plan = json.loads(json_match.group())
                # Validate URLs are valid HTTP(S)
                plan["urls"] = [
                    u for u in plan.get("urls", [])
                    if urlparse(u).scheme in ("http", "https")
                ]
                if not plan["urls"]:
                    plan["urls"] = [url]
                return plan

        except Exception as e:
            logger.error("Crawl plan failed: %s", e)

        return {"urls": [url], "strategy": "fallback to single page"}
