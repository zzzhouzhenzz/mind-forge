"""Fetch a structural skeleton for a topic from Wikipedia.

This gives the LLM a grounded starting outline instead of making it invent
structure from scratch. We try a few URL shapes in order and extract H2/H3
headings as a tree."""

import logging
import re
from dataclasses import dataclass
from urllib.parse import quote

from bs4 import BeautifulSoup

from mind_collector.fetcher import Fetcher

logger = logging.getLogger(__name__)


@dataclass
class Skeleton:
    source_url: str = ""
    title: str = ""
    sections: list[str] = None
    summary: str = ""

    def __post_init__(self):
        if self.sections is None:
            self.sections = []

    def to_prompt_block(self) -> str:
        if not self.sections and not self.summary:
            return "(no skeleton found — reason about structure from scratch)"
        lines = [f"Source: {self.source_url}", f"Title: {self.title}", ""]
        if self.summary:
            lines += ["Summary (first paragraph):", self.summary, ""]
        if self.sections:
            lines += ["Section headings:"]
            lines += [f"- {s}" for s in self.sections[:40]]
        return "\n".join(lines)


def _title_variants(topic: str) -> list[str]:
    t = topic.strip()
    underscored = re.sub(r"\s+", "_", t)
    cased = underscored[:1].upper() + underscored[1:] if underscored else underscored
    return [
        f"Outline_of_{cased}",
        f"List_of_{cased}_topics",
        f"Glossary_of_{cased}",
        cased,
    ]


def _extract_sections(html: str) -> tuple[str, list[str], str]:
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("h1")
    title = title_tag.get_text(strip=True) if title_tag else ""
    sections: list[str] = []
    for tag in soup.find_all(["h2", "h3"]):
        txt = tag.get_text(" ", strip=True)
        # Strip "[edit]" suffixes
        txt = re.sub(r"\[\s*edit\s*\]", "", txt, flags=re.IGNORECASE).strip()
        if not txt:
            continue
        if txt.lower() in {"contents", "references", "external links", "see also",
                           "further reading", "notes", "bibliography"}:
            continue
        sections.append(txt)
    # First substantive paragraph
    summary = ""
    for p in soup.find_all("p"):
        text = p.get_text(" ", strip=True)
        if len(text) > 80:
            summary = text
            break
    return title, sections, summary


def fetch_skeleton(topic: str, *, fetcher: Fetcher | None = None) -> Skeleton:
    """Try a few Wikipedia URL shapes and return the first that yields content."""
    fetcher = fetcher or Fetcher()
    for variant in _title_variants(topic):
        url = f"https://en.wikipedia.org/wiki/{quote(variant)}"
        logger.debug("Trying skeleton URL: %s", url)
        import httpx
        try:
            # Use direct httpx + BS4 to get the raw HTML (trafilatura strips structure)
            resp = httpx.get(url, follow_redirects=True, timeout=15,
                             headers={"User-Agent": "vibe-search/0.1"})
            if resp.status_code != 200:
                continue
            title, sections, summary = _extract_sections(resp.text)
            if sections:
                return Skeleton(
                    source_url=str(resp.url),
                    title=title,
                    sections=sections,
                    summary=summary,
                )
        except Exception as exc:
            logger.warning("Skeleton fetch failed for %s: %s", url, exc)
            continue
    return Skeleton()
