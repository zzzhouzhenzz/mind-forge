"""Comprehension engine: converts raw text to structured notes via Claude."""

import json
import logging
import shutil
import subprocess
import time

import anthropic

from mind_loop import config
from mind_vault.models import Note, Source

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a knowledge extraction engine. Your job is to read raw article or document text \
and decompose it into atomic concept notes suitable for a personal knowledge vault \
(Obsidian-style).

For each key concept in the source material, produce one note. Notes should be atomic — \
one idea per note, written concisely. Use the vault context (list of existing topics and \
note counts) to link new notes to existing concepts where relevant.

Return ONLY valid JSON — no markdown fences, no prose, no commentary. The JSON must \
match this exact schema:

{
  "concepts": [
    {
      "title": "<short descriptive title>",
      "tags": ["<tag1>", "<tag2>"],
      "aliases": ["<alias1>"],
      "content": "<concise explanation of the concept>",
      "topic": "<primary topic area>",
      "links": ["<title of related existing note>"]
    }
  ],
  "source": {
    "title": "<title of the source article/document>",
    "source_type": "<article|pdf|youtube|other>",
    "summary": "<1-3 sentence summary of the source>"
  }
}

Guidelines:
- Break content into the smallest meaningful concepts (one idea per note).
- Assign 2-5 relevant lowercase hyphenated tags per concept.
- Use vault_context to populate "links" — only link to topics/notes that exist.
- "topic" should be the single most relevant top-level subject area.
- "aliases" should include common alternative names for the concept (can be empty list).
- Do not include markdown in "content" — plain prose only.
"""


class ClaudeComprehension:
    """Calls Claude to extract structured notes from raw text."""

    def __init__(self, client=None):
        if client is None:
            self._client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY or None)
        else:
            self._client = client

    def _build_prompt(self, raw_text: str, vault_context: str) -> str:
        """Build the user message with raw text and vault context embedded."""
        return (
            f"## Vault Context\n\n"
            f"{vault_context}\n\n"
            f"## Source Text\n\n"
            f"{raw_text}"
        )

    def _parse_response(self, response_text: str, source_url: str) -> tuple[list[Note], Source]:
        """Parse Claude's JSON response into Note and Source objects."""
        try:
            data = json.loads(response_text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON from Claude: {exc}") from exc

        concepts = data.get("concepts", [])
        source_data = data.get("source", {})

        notes = [
            Note(
                title=c["title"],
                tags=c.get("tags", []),
                aliases=c.get("aliases", []),
                content=c.get("content", ""),
                topic=c.get("topic", ""),
                links=c.get("links", []),
                source_url=source_url,
            )
            for c in concepts
        ]

        source = Source(
            url=source_url,
            title=source_data.get("title", ""),
            source_type=source_data.get("source_type", "article"),
            summary=source_data.get("summary", ""),
            concept_notes=[n.title for n in notes],
        )

        return notes, source

    def comprehend(
        self,
        raw_text: str,
        vault_context: str,
        source_url: str,
    ) -> tuple[list[Note], Source]:
        """Call Claude API to extract structured notes from raw_text.

        Retries up to config.CLAUDE_RETRIES times on API errors with backoff.
        """
        user_prompt = self._build_prompt(raw_text, vault_context)
        last_exc: Exception | None = None

        for attempt in range(config.CLAUDE_RETRIES + 1):
            try:
                message = self._client.messages.create(
                    model=config.MODEL,
                    max_tokens=4096,
                    system=SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                response_text = message.content[0].text
                return self._parse_response(response_text, source_url=source_url)
            except Exception as exc:
                last_exc = exc
                logger.error(
                    "Claude API error on attempt %d/%d: %s",
                    attempt + 1,
                    config.CLAUDE_RETRIES + 1,
                    exc,
                )
                if attempt < config.CLAUDE_RETRIES:
                    sleep_secs = 2 ** attempt
                    logger.info("Retrying in %ss...", sleep_secs)
                    time.sleep(sleep_secs)

        raise RuntimeError(
            f"Claude API failed after {config.CLAUDE_RETRIES + 1} attempts"
        ) from last_exc


# JSON schema for --json-schema structured output
_RESPONSE_SCHEMA = json.dumps({
    "type": "object",
    "properties": {
        "concepts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "aliases": {"type": "array", "items": {"type": "string"}},
                    "content": {"type": "string"},
                    "topic": {"type": "string"},
                    "links": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "tags", "content", "topic"],
            },
        },
        "source": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "source_type": {"type": "string"},
                "summary": {"type": "string"},
            },
            "required": ["title", "source_type", "summary"],
        },
    },
    "required": ["concepts", "source"],
})


class ClaudeCodeComprehension:
    """Calls Claude Code CLI (claude -p) to extract structured notes.

    Uses Claude Max subscription instead of Anthropic API keys.
    """

    def __init__(self, model: str = "opus"):
        self._model = model
        self._claude_path = shutil.which("claude")
        if not self._claude_path:
            raise RuntimeError("claude CLI not found in PATH")

    def _build_prompt(self, raw_text: str, vault_context: str) -> str:
        return (
            f"{SYSTEM_PROMPT}\n\n"
            f"## Vault Context\n\n"
            f"{vault_context}\n\n"
            f"## Source Text\n\n"
            f"{raw_text}"
        )

    def _parse_response(self, response_text: str, source_url: str) -> tuple[list[Note], Source]:
        """Parse response from claude -p --output-format json.

        With --json-schema, structured output is in the 'structured_output' field.
        Without it, the text result is in the 'result' field.
        """
        try:
            outer = json.loads(response_text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON from Claude Code: {exc}\nRaw: {response_text[:500]}") from exc

        if outer.get("is_error"):
            raise RuntimeError(f"Claude Code returned error: {outer.get('result', 'unknown')}")

        # --json-schema puts parsed data in structured_output
        if "structured_output" in outer and outer["structured_output"]:
            data = outer["structured_output"]
        elif "result" in outer and outer["result"]:
            # Fallback: parse result as JSON string
            try:
                data = json.loads(outer["result"])
            except (json.JSONDecodeError, TypeError) as exc:
                raise ValueError(f"Could not parse result as JSON: {exc}") from exc
        else:
            raise ValueError(f"No structured_output or result in response")

        concepts = data.get("concepts", [])
        source_data = data.get("source", {})

        notes = [
            Note(
                title=c["title"],
                tags=c.get("tags", []),
                aliases=c.get("aliases", []),
                content=c.get("content", ""),
                topic=c.get("topic", ""),
                links=c.get("links", []),
                source_url=source_url,
            )
            for c in concepts
        ]

        source = Source(
            url=source_url,
            title=source_data.get("title", ""),
            source_type=source_data.get("source_type", "article"),
            summary=source_data.get("summary", ""),
            concept_notes=[n.title for n in notes],
        )

        return notes, source

    def comprehend(
        self,
        raw_text: str,
        vault_context: str,
        source_url: str,
    ) -> tuple[list[Note], Source]:
        """Call claude CLI to extract structured notes from raw_text."""
        prompt = self._build_prompt(raw_text, vault_context)

        cmd = [
            self._claude_path,
            "-p",
            "--model", self._model,
            "--output-format", "json",
            "--json-schema", _RESPONSE_SCHEMA,
            "--permission-mode", "bypassPermissions",
            "--no-session-persistence",
        ]

        logger.info("Calling claude CLI for comprehension (%d chars input)", len(raw_text))

        for attempt in range(config.CLAUDE_RETRIES + 1):
            try:
                result = subprocess.run(
                    cmd,
                    input=prompt,
                    capture_output=True,
                    text=True,
                    timeout=300,  # 5 minute timeout
                )
                if result.returncode != 0:
                    raise RuntimeError(f"claude CLI exited with code {result.returncode}: {result.stderr[:500]}")

                return self._parse_response(result.stdout, source_url=source_url)

            except Exception as exc:
                logger.error(
                    "Claude Code error on attempt %d/%d: %s",
                    attempt + 1, config.CLAUDE_RETRIES + 1, exc,
                )
                if attempt < config.CLAUDE_RETRIES:
                    sleep_secs = 2 ** attempt
                    logger.info("Retrying in %ss...", sleep_secs)
                    time.sleep(sleep_secs)

        raise RuntimeError(f"Claude Code failed after {config.CLAUDE_RETRIES + 1} attempts")
