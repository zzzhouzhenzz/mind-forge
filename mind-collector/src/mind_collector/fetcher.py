"""Content fetcher — downloads and extracts text from URLs."""

import json
import logging
import subprocess
import shutil
import time
from dataclasses import dataclass, field
from enum import Enum
from urllib.parse import urlparse, parse_qs

import httpx
import trafilatura
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi

from mind_collector import config

logger = logging.getLogger(__name__)


class ContentType(Enum):
    ARTICLE = "article"
    PDF = "pdf"
    YOUTUBE = "youtube"
    X_POST = "x_post"
    UNSUPPORTED = "unsupported"


@dataclass
class FetchResult:
    success: bool
    text: str = ""
    title: str = ""
    source_type: str = ""
    error: str = ""
    truncated: bool = False


# Image and binary extensions that are not text content
_UNSUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".mp4", ".mp3", ".zip"}

# Domains that are unsupported (social media without scrapers)
_UNSUPPORTED_DOMAINS = {"instagram.com", "tiktok.com"}

# X/Twitter domains — handled by xscraper
_X_DOMAINS = {"twitter.com", "x.com", "www.twitter.com", "www.x.com", "mobile.twitter.com"}

_YOUTUBE_DOMAINS = {"youtube.com", "www.youtube.com", "youtu.be", "m.youtube.com"}


class Fetcher:
    def __init__(self, max_length: int = config.MAX_CONTENT_LENGTH):
        self.max_length = max_length

    @staticmethod
    def detect_type(url: str) -> ContentType:
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        path = parsed.path.lower()

        if hostname in _YOUTUBE_DOMAINS:
            return ContentType.YOUTUBE

        if hostname in _X_DOMAINS:
            return ContentType.X_POST

        if hostname in _UNSUPPORTED_DOMAINS:
            return ContentType.UNSUPPORTED

        _, _, ext = path.rpartition(".")
        if ext and f".{ext}" in _UNSUPPORTED_EXTENSIONS:
            return ContentType.UNSUPPORTED

        if path.endswith(".pdf") or f".pdf" in path:
            return ContentType.PDF

        return ContentType.ARTICLE

    def fetch(self, url: str, **kwargs) -> FetchResult:
        content_type = self.detect_type(url)

        if content_type == ContentType.UNSUPPORTED:
            return FetchResult(
                success=False,
                source_type=ContentType.UNSUPPORTED.value,
                error=f"Unsupported content type for URL: {url}",
            )

        if content_type == ContentType.X_POST:
            return self._fetch_x(url, **kwargs)

        if content_type == ContentType.ARTICLE:
            result = self._fetch_article(url)
        elif content_type == ContentType.PDF:
            result = self._fetch_pdf(url)
        elif content_type == ContentType.YOUTUBE:
            result = self._fetch_youtube(url)
        else:
            return FetchResult(success=False, error=f"Unknown content type: {content_type}")

        if result.success and self.max_length and len(result.text) > self.max_length:
            result.text = result.text[: self.max_length]
            result.truncated = True

        return result

    def _fetch_article(self, url: str) -> FetchResult:
        last_error = ""
        for attempt in range(config.FETCH_RETRIES):
            if attempt > 0:
                backoff = config.FETCH_RETRY_BACKOFF ** attempt
                logger.debug("Retry %d for %s, sleeping %.1fs", attempt, url, backoff)
                time.sleep(backoff)

            html = trafilatura.fetch_url(url)
            if html is None:
                last_error = f"fetch_url returned None (attempt {attempt + 1})"
                logger.warning("fetch_url failed for %s (attempt %d)", url, attempt + 1)
                continue

            # Try trafilatura extraction first
            text = trafilatura.extract(html)
            if text:
                metadata = trafilatura.extract_metadata(html)
                title = ""
                if metadata:
                    title = metadata.title or ""
                return FetchResult(
                    success=True,
                    text=text,
                    title=title,
                    source_type=ContentType.ARTICLE.value,
                )

            # Trafilatura extracted HTML but returned no text — fall back to httpx + BS4
            logger.debug("trafilatura.extract returned None for %s, falling back to BS4", url)
            try:
                response = httpx.get(url, follow_redirects=True, timeout=15)
                soup = BeautifulSoup(response.text, "html.parser")
                paragraphs = soup.find_all("p")
                text = "\n".join(p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True))
                if text:
                    title_tag = soup.find("title")
                    title = title_tag.get_text(strip=True) if title_tag else ""
                    return FetchResult(
                        success=True,
                        text=text,
                        title=title,
                        source_type=ContentType.ARTICLE.value,
                    )
            except Exception as exc:
                logger.warning("BS4 fallback failed for %s: %s", url, exc)
                last_error = str(exc)

            # Both methods failed on this attempt — retry
            last_error = "trafilatura and BS4 fallback both failed"

        return FetchResult(
            success=False,
            source_type=ContentType.ARTICLE.value,
            error=last_error or f"Failed to fetch {url} after {config.FETCH_RETRIES} attempts",
        )

    def _fetch_youtube(self, url: str) -> FetchResult:
        video_id = self._extract_video_id(url)
        if not video_id:
            return FetchResult(
                success=False,
                source_type=ContentType.YOUTUBE.value,
                error=f"Could not extract video ID from URL: {url}",
            )

        try:
            yt = YouTubeTranscriptApi()
            transcript = yt.fetch(video_id)
            text = "\n".join(snippet.text for snippet in transcript.snippets)
            return FetchResult(
                success=True,
                text=text,
                title="",
                source_type=ContentType.YOUTUBE.value,
            )
        except Exception as exc:
            logger.error("YouTube transcript fetch failed for %s: %s", url, exc)
            return FetchResult(
                success=False,
                source_type=ContentType.YOUTUBE.value,
                error=str(exc),
            )

    def _fetch_pdf(self, url: str) -> FetchResult:
        try:
            import pymupdf  # noqa: PLC0415 — optional heavy import

            response = httpx.get(url, follow_redirects=True, timeout=30)
            response.raise_for_status()
            doc = pymupdf.open(stream=response.content, filetype="pdf")
            pages = [page.get_text() for page in doc]
            text = "\n".join(pages)
            return FetchResult(
                success=True,
                text=text,
                title="",
                source_type=ContentType.PDF.value,
            )
        except Exception as exc:
            logger.error("PDF fetch failed for %s: %s", url, exc)
            return FetchResult(
                success=False,
                source_type=ContentType.PDF.value,
                error=str(exc),
            )

    def _fetch_x(self, url: str, **kwargs) -> FetchResult:
        """Fetch X/Twitter content via the xscraper module."""
        try:
            from mind_collector.xscraper.scraper import scrape_to_fetch_result
            result = scrape_to_fetch_result(
                url,
                link_strategy=kwargs.get("link_strategy", "basic"),
                headless=kwargs.get("headless", True),
                max_posts=kwargs.get("max_posts", 50),
                since=kwargs.get("since"),
            )
            if result.success and self.max_length and len(result.text) > self.max_length:
                result.text = result.text[: self.max_length]
                result.truncated = True
            return result
        except ImportError:
            logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
            return FetchResult(
                success=False,
                source_type=ContentType.X_POST.value,
                error="Playwright not installed. Run: pip install playwright && playwright install chromium",
            )
        except Exception as exc:
            logger.error("X fetch failed for %s: %s", url, exc)
            return FetchResult(
                success=False,
                source_type=ContentType.X_POST.value,
                error=str(exc),
            )

    @staticmethod
    def is_playlist_url(url: str) -> bool:
        """Check if URL is a YouTube playlist (not an individual video)."""
        parsed = urlparse(url)
        hostname = parsed.hostname or ""
        if hostname not in _YOUTUBE_DOMAINS:
            return False
        qs = parse_qs(parsed.query)
        # It's a playlist if it has a list= param but no v= param
        return "list" in qs and "v" not in qs

    @staticmethod
    def expand_playlist(url: str) -> list[dict]:
        """Expand a YouTube playlist URL into individual video entries.

        Returns list of dicts with 'id', 'title', 'url' for each video.
        Requires yt-dlp to be installed.
        """
        import sys
        from pathlib import Path
        # Check system PATH first, then the current venv's bin directory
        yt_dlp = shutil.which("yt-dlp")
        if not yt_dlp:
            venv_bin = Path(sys.executable).parent / "yt-dlp"
            if venv_bin.exists():
                yt_dlp = str(venv_bin)
        if not yt_dlp:
            raise RuntimeError("yt-dlp is required for playlist support. Install with: pip install yt-dlp")

        result = subprocess.run(
            [yt_dlp, "--flat-playlist", "--dump-json", "--no-warnings", url],
            capture_output=True, text=True, timeout=60,
        )
        if result.returncode != 0:
            raise RuntimeError(f"yt-dlp failed: {result.stderr.strip()}")

        videos = []
        for line in result.stdout.strip().split("\n"):
            if not line:
                continue
            data = json.loads(line)
            video_id = data.get("id", "")
            videos.append({
                "id": video_id,
                "title": data.get("title", ""),
                "url": f"https://www.youtube.com/watch?v={video_id}",
            })
        return videos

    @staticmethod
    def _extract_video_id(url: str) -> str:
        parsed = urlparse(url)
        hostname = parsed.hostname or ""

        # youtu.be/<id>
        if hostname == "youtu.be":
            return parsed.path.lstrip("/")

        # youtube.com/embed/<id>
        if "/embed/" in parsed.path:
            return parsed.path.split("/embed/")[1].split("/")[0]

        # youtube.com/watch?v=<id>
        qs = parse_qs(parsed.query)
        if "v" in qs:
            return qs["v"][0]

        return ""
