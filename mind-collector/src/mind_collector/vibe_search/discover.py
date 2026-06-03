"""Main discovery orchestrator.

Given a topic string, produces a two-level topic tree with candidate source
URLs per leaf. Uses Wikipedia as a structural skeleton and Claude + the
`web_search` tool for fresh, non-training-data source discovery."""

import json
import logging
import os
import re
import shutil
import subprocess
from typing import Callable

import anthropic

from mind_collector.vibe_search.plan import VibeSearchPlan
from mind_collector.vibe_search.skeletons import Skeleton, fetch_skeleton

logger = logging.getLogger(__name__)


MODEL = os.environ.get("VIBE_SEARCH_MODEL", "claude-opus-4-7")
CLI_MODEL = os.environ.get("VIBE_SEARCH_CLI_MODEL", "opus")
MAX_WEB_SEARCH_USES = 15
MAX_TOKENS = 16000
CLI_TIMEOUT_S = int(os.environ.get("VIBE_SEARCH_CLI_TIMEOUT", "600"))


SYSTEM_PROMPT = """You are vibe-search, a research-bootstrap planner. You are given a topic name. \
Your job is to produce a two-level topic map of the field together with 2–3 high-quality source \
URLs per leaf subtopic.

Rules:
- Use the `web_search` tool to VERIFY URLs and find fresh, authoritative sources. \
  Do NOT rely on URLs from memory — they may be stale or hallucinated.
- Mix classic foundational references and recent (last ~18 months) material.
- Prefer primary sources: papers, docs, well-known blogs, reputable institutional pages, \
  curated lists, seminal books' chapter pages. Avoid SEO content farms.
- Keep the tree narrow and useful: ~8–15 top-level topics, ~2–4 subtopics each, ~2–3 sources per leaf.
- Return a final JSON object ONLY — no prose outside the JSON fence.

Output schema (strict):
```json
{
  "skeleton_summary": "1-2 sentences on the overall shape of the field",
  "notes": "brief operator commentary — caveats, gaps, what's intentionally excluded",
  "topics": [
    {
      "name": "Top-level topic",
      "description": "1 line",
      "subtopics": [
        {
          "name": "Subtopic",
          "description": "1 line",
          "sources": [
            {"url": "...", "title": "...", "kind": "classic|recent|reference|community|paper",
             "rationale": "1 sentence why this is worth ingesting"}
          ]
        }
      ]
    }
  ]
}
```"""


def _build_user_prompt(topic: str, skeleton: Skeleton, *, max_top: int, max_sub: int,
                      sources_per_leaf: int) -> str:
    return f"""Topic: {topic}

Shape targets: up to {max_top} top-level topics, up to {max_sub} subtopics each, \
exactly {sources_per_leaf} sources per subtopic (leaf).

Structural starting point from Wikipedia (use as scaffolding; improve and reorganize \
freely — do not just copy it):

{skeleton.to_prompt_block()}

Go. Use `web_search` to verify every URL you propose. Return JSON per the schema in the system prompt."""


_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def _extract_json(text: str) -> dict:
    """Tolerant JSON extractor — prefers fenced block, falls back to widest brace span."""
    m = _JSON_FENCE_RE.search(text)
    if m:
        return json.loads(m.group(1))
    # Fallback: first { to last }
    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last != -1 and last > first:
        return json.loads(text[first:last + 1])
    raise ValueError("No JSON object found in model output")


def _assistant_text(response) -> str:
    out = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            out.append(block.text)
    return "\n".join(out)


def _pick_backend(explicit: str | None) -> str:
    if explicit in {"sdk", "cli"}:
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "sdk"
    if shutil.which("claude"):
        return "cli"
    raise RuntimeError(
        "vibe_search needs either ANTHROPIC_API_KEY (sdk backend) or the `claude` CLI on PATH "
        "(cli backend). Set one or pass backend='sdk'|'cli' explicitly."
    )


def _call_via_cli(system_prompt: str, user_prompt: str, *, model: str = CLI_MODEL) -> str:
    """Call the local `claude` CLI — uses Claude Code's built-in WebSearch tool."""
    claude = shutil.which("claude")
    if not claude:
        raise RuntimeError("claude CLI not on PATH")
    combined = f"{system_prompt}\n\n---\n\n{user_prompt}"
    cmd = [
        claude, "-p",
        "--model", model,
        "--output-format", "json",
        "--permission-mode", "bypassPermissions",
        "--no-session-persistence",
    ]
    logger.info("vibe-search: invoking claude CLI (model=%s) timeout=%ss", model, CLI_TIMEOUT_S)
    result = subprocess.run(
        cmd, input=combined, capture_output=True, text=True, timeout=CLI_TIMEOUT_S,
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude CLI failed (code {result.returncode}): {result.stderr[:500]}")
    outer = json.loads(result.stdout)
    return outer.get("result", "")


def _call_via_sdk(client: anthropic.Anthropic, system_prompt: str, user_prompt: str) -> str:
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
        tools=[{
            "type": "web_search_20260209",
            "name": "web_search",
            "max_uses": MAX_WEB_SEARCH_USES,
        }],
        thinking={"type": "adaptive"},
    )
    return _assistant_text(response)


def discover(
    topic: str,
    *,
    max_top_topics: int = 12,
    max_subtopics: int = 3,
    sources_per_leaf: int = 3,
    gated: bool = False,
    gate_callback: Callable[[Skeleton, str], bool] | None = None,
    client: anthropic.Anthropic | None = None,
    skeleton: Skeleton | None = None,
    backend: str | None = None,
) -> VibeSearchPlan:
    """Produce a VibeSearchPlan for the given topic.

    Args:
        topic: Topic name (e.g. "quantitative trading").
        gated: If True, invoke gate_callback after skeleton fetch. Return value
            decides whether to proceed with LLM call.
        gate_callback: Optional callable(skeleton, planned_prompt) -> bool.
        client: Optional Anthropic client override (for tests; implies sdk backend).
        skeleton: Optional pre-fetched skeleton (for tests / offline use).
        backend: 'sdk' (Anthropic Python SDK + web_search tool, requires API key) or
            'cli' (local `claude` CLI, uses its native WebSearch). Auto-detects when omitted."""
    skel = skeleton if skeleton is not None else fetch_skeleton(topic)
    user_prompt = _build_user_prompt(
        topic, skel,
        max_top=max_top_topics, max_sub=max_subtopics,
        sources_per_leaf=sources_per_leaf,
    )

    if gated and gate_callback is not None:
        if not gate_callback(skel, user_prompt):
            logger.info("Gate callback declined — returning empty plan")
            return VibeSearchPlan(topic=topic, skeleton_summary=skel.summary,
                                  notes="Declined at gate.")

    if client is not None:
        backend = "sdk"
    backend = _pick_backend(backend)
    logger.info("vibe-search: backend=%s topic=%r", backend, topic)

    if backend == "sdk":
        client = client or anthropic.Anthropic()
        text = _call_via_sdk(client, SYSTEM_PROMPT, user_prompt)
    else:
        text = _call_via_cli(SYSTEM_PROMPT, user_prompt)

    try:
        data = _extract_json(text)
    except Exception as exc:
        logger.error("Failed to parse plan JSON: %s\n---\n%s\n---", exc, text[:2000])
        raise

    plan = VibeSearchPlan.from_dict(topic, data)
    if not plan.skeleton_summary and skel.summary:
        plan.skeleton_summary = skel.summary
    logger.info("vibe-search: built plan with %d top topics / %d URLs",
                len(plan.topics), plan.url_count())
    return plan
