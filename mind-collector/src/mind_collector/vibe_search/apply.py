"""Apply a VibeSearchPlan — write stub notes to mind-vault and submit URLs to mind-loop."""

import logging
import os
from dataclasses import dataclass

import httpx

from mind_collector.vibe_search.plan import Source, Topic, VibeSearchPlan

logger = logging.getLogger(__name__)


@dataclass
class ApplyReport:
    notes_written: int = 0
    urls_submitted: int = 0
    urls_failed: int = 0
    vault_errors: list[str] = None
    loop_errors: list[str] = None

    def __post_init__(self):
        if self.vault_errors is None:
            self.vault_errors = []
        if self.loop_errors is None:
            self.loop_errors = []


def _flatten_subtopics(top: Topic) -> list[Topic]:
    return top.subtopics or [top]


def _stub_content(root_topic: str, top: Topic, sub: Topic, sources: list[Source]) -> str:
    lines = [
        f"> Stub note created by vibe-search for **{root_topic} → {top.name} → {sub.name}**.",
        "> Sources below will be ingested by mind-loop; this note will be enriched as notes are generated.",
        "",
    ]
    if sub.description:
        lines += [sub.description, ""]
    if sources:
        lines.append("## Candidate sources")
        for s in sources:
            tag = f" _[{s.kind}]_" if s.kind else ""
            lines.append(f"- [{s.title or s.url}]({s.url}){tag}")
            if s.rationale:
                lines.append(f"  - {s.rationale}")
    return "\n".join(lines)


def apply_plan(
    plan: VibeSearchPlan,
    *,
    vault=None,
    mind_loop_url: str | None = None,
    mind_loop_api_key: str | None = None,
    write_notes: bool = True,
    submit_urls: bool = True,
    http_client: httpx.Client | None = None,
) -> ApplyReport:
    """Apply a plan's side effects.

    Args:
        vault: A mind_vault.Vault instance (optional; skipped if None).
        mind_loop_url: Base URL of a running mind-loop API (optional).
        mind_loop_api_key: API key, defaults to env MIND_LOOP_API_KEY."""
    report = ApplyReport()
    mind_loop_url = mind_loop_url or os.environ.get("MIND_LOOP_URL")
    mind_loop_api_key = mind_loop_api_key or os.environ.get("MIND_LOOP_API_KEY", "")

    if vault is not None and write_notes:
        try:
            from mind_vault import Note  # noqa: PLC0415
        except Exception as exc:
            logger.error("mind_vault import failed: %s", exc)
            report.vault_errors.append(f"import: {exc}")
            vault = None

    if vault is not None and write_notes:
        for top in plan.topics:
            for sub in _flatten_subtopics(top):
                leaf_sources = sub.sources if sub is not top else top.sources
                try:
                    note = Note(
                        title=f"{plan.topic}: {top.name} — {sub.name}" if sub is not top
                              else f"{plan.topic}: {top.name}",
                        tags=["vibe-search", "stub", _slug(plan.topic)],
                        content=_stub_content(plan.topic, top, sub, leaf_sources),
                        topic=plan.topic,
                        links=[s.title for s in leaf_sources if s.title],
                    )
                    vault.write_note(note)
                    report.notes_written += 1
                except Exception as exc:
                    logger.warning("vault.write_note failed: %s", exc)
                    report.vault_errors.append(str(exc))

    if mind_loop_url and submit_urls:
        client = http_client or httpx.Client(timeout=15)
        owns_client = http_client is None
        try:
            for _, src in plan.iter_sources():
                try:
                    resp = client.post(
                        f"{mind_loop_url.rstrip('/')}/api/links",
                        json={"url": src.url},
                        headers={"X-API-Key": mind_loop_api_key},
                    )
                    if 200 <= resp.status_code < 300:
                        report.urls_submitted += 1
                    else:
                        report.urls_failed += 1
                        report.loop_errors.append(f"{resp.status_code} for {src.url}")
                except Exception as exc:
                    report.urls_failed += 1
                    report.loop_errors.append(f"{exc} for {src.url}")
        finally:
            if owns_client:
                client.close()

    return report


def _slug(s: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
