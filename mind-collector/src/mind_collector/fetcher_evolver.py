"""Fetcher evolver — asks LLM to write custom fetchers when default parsing is poor."""

import json
import logging
import re
import shutil
import subprocess

from mind_collector.fetcher_registry import FetcherRegistry

logger = logging.getLogger(__name__)

EVALUATE_PROMPT = """\
You are a knowledge ingestion system evaluating how well you can digest a given URL.

Ask yourself: "Do I have a good enough method to extract and digest this type of content? \
Is the extraction capturing the real substance, or am I missing important information?"

Given the URL and the text our default fetcher extracted, evaluate:

1. **Content quality**: Did we capture the actual content, or mostly boilerplate/navigation?
2. **Completeness**: Is important information missing (structured data, code, tables, lists)?
3. **Site characteristics**: Does this site need special handling (JavaScript rendering, \
   API access, RSS feeds, special selectors)?
4. **Domain expertise**: Do sites like this have known patterns that a custom fetcher handles better?

Return ONLY valid JSON:
{
  "verdict": "good_enough" or "needs_custom_fetcher",
  "reason": "<brief explanation of your assessment>",
  "fetcher_hints": "<if needs_custom_fetcher: what approach would extract better content>"
}
"""

WRITE_FETCHER_PROMPT = """\
You are a Python developer writing a custom web fetcher function.

Write a Python function called `fetch(url)` that:
1. Takes a URL string as input
2. Returns a dict: {"text": "<extracted text>", "title": "<page title>"}
3. Extracts the main content better than the default trafilatura approach

Context about why a custom fetcher is needed:
{reason}
{hints}

Available libraries (already installed): httpx, beautifulsoup4 (bs4), trafilatura, lxml
Do NOT use: selenium, playwright, or anything requiring a browser.
Do NOT use: asyncio or async functions.

Return ONLY the Python code — no markdown fences, no explanation, just the function.
The function must be self-contained (all imports inside or before the function).

Example:
import httpx
from bs4 import BeautifulSoup

def fetch(url):
    response = httpx.get(url, follow_redirects=True, timeout=15)
    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.find("title").get_text(strip=True) if soup.find("title") else ""
    article = soup.select_one(".article-content, .post-body, article, main")
    if article:
        text = article.get_text(separator="\\n", strip=True)
    else:
        text = "\\n".join(p.get_text(strip=True) for p in soup.find_all("p"))
    return {"text": text, "title": title}
"""


class FetcherEvolver:
    """Evaluates fetch quality and evolves custom fetchers via LLM."""

    def __init__(self, registry: FetcherRegistry):
        self.registry = registry
        self._claude_path = shutil.which("claude")
        if not self._claude_path:
            raise RuntimeError("claude CLI not found in PATH")

    def evaluate_and_evolve(
        self,
        url: str,
        default_text: str,
        on_status=None,
    ) -> dict:
        """Evaluate default fetch result and potentially create a custom fetcher.

        Args:
            url: The URL that was fetched.
            default_text: Text from the default fetcher.
            on_status: Callback(status_message) for progress updates.

        Returns:
            {"evolved": False, "text": default_text} if default is fine, or
            {"evolved": True, "text": better_text, "title": title, "pattern": domain,
             "description": what_the_fetcher_does}
        """
        if on_status:
            on_status("Analyzing content extraction...")

        # Step 1: Ask LLM if default fetch is good enough
        verdict = self._evaluate(url, default_text)

        if verdict.get("verdict") == "good_enough":
            logger.info("Default fetch is good enough for %s", url)
            return {"evolved": False, "text": default_text}

        reason = verdict.get("reason", "Default fetch produced poor results")
        hints = verdict.get("fetcher_hints", "")
        logger.info("Evolving fetcher for %s: %s", url, reason)

        if on_status:
            on_status(f"Adapting: {reason}")

        # Step 2: Ask LLM to write a custom fetcher
        if on_status:
            on_status("Engineering custom extractor...")

        code = self._write_fetcher(url, reason, hints)
        if not code:
            logger.warning("LLM failed to write fetcher code for %s", url)
            return {"evolved": False, "text": default_text}

        # Step 3: Test the custom fetcher in sandbox
        if on_status:
            on_status("Sandbox: validating new extractor...")

        test_result = self.registry.test_fetcher_code(code, url)

        if not test_result.get("success"):
            logger.warning(
                "Custom fetcher test failed for %s: %s", url, test_result.get("error")
            )
            if on_status:
                on_status("Mutating: fixing extractor...")
            code = self._fix_fetcher(code, test_result.get("error", ""), url, reason, hints)
            if code:
                test_result = self.registry.test_fetcher_code(code, url)

        if not test_result.get("success"):
            logger.warning("Custom fetcher failed after retry for %s", url)
            if on_status:
                on_status("Adaptation failed, using default")
            return {"evolved": False, "text": default_text}

        new_text = test_result.get("text", "")
        new_title = test_result.get("title", "")

        # Step 4: Validate the new result is actually better
        if len(new_text.strip()) <= len(default_text.strip()) * 0.5:
            logger.info("Custom fetcher produced less text, keeping default for %s", url)
            if on_status:
                on_status("New extractor not superior, using default")
            return {"evolved": False, "text": default_text}

        # Step 5: Register the fetcher for future use
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
        description = f"Custom extractor for {domain}: {reason}"

        self.registry.register(
            pattern=domain,
            code=code,
            description=description,
        )

        if on_status:
            on_status(f"Evolved! Learned to extract {domain}")

        logger.info("Fetcher evolved for %s: %s", domain, description)

        return {
            "evolved": True,
            "text": new_text,
            "title": new_title,
            "pattern": domain,
            "description": description,
        }

    def _evaluate(self, url: str, text: str) -> dict:
        """Ask LLM if the default fetch is good enough."""
        truncated = text[:2000] if text else "(empty — no text extracted)"
        prompt = f"""{EVALUATE_PROMPT}

## URL
{url}

## Extracted Text (first 2000 chars)
{truncated}

## Stats
- Text length: {len(text)} characters
- Non-empty lines: {len([l for l in text.split(chr(10)) if l.strip()])}
"""
        result = self._call_llm(prompt, model="haiku")
        try:
            match = re.search(r"\{.*\}", result, re.DOTALL)
            if match:
                return json.loads(match.group())
        except (json.JSONDecodeError, AttributeError):
            pass
        return {"verdict": "good_enough", "reason": "Could not parse evaluation"}

    def _write_fetcher(self, url: str, reason: str, hints: str) -> str | None:
        """Ask LLM to write a custom fetcher function."""
        prompt = WRITE_FETCHER_PROMPT.format(reason=reason, hints=hints)
        prompt += f"\n\nTarget URL to handle: {url}\n"

        result = self._call_llm(prompt, model="sonnet")
        if not result:
            return None

        # Strip markdown fences if present
        code = result.strip()
        code = re.sub(r"^```python\s*\n?", "", code)
        code = re.sub(r"\n?```\s*$", "", code)

        # Basic validation: must define fetch()
        if "def fetch(" not in code:
            logger.warning("Generated code doesn't define fetch(): %s", code[:200])
            return None

        return code

    def _fix_fetcher(self, code: str, error: str, url: str, reason: str, hints: str) -> str | None:
        """Ask LLM to fix a broken fetcher."""
        prompt = f"""The custom fetcher you wrote failed with this error:

{error}

Here's the code that failed:
```python
{code}
```

Fix the code. Return ONLY the fixed Python code, no markdown fences.
The function must be called `fetch(url)` and return {{"text": "...", "title": "..."}}.

Target URL: {url}
Original reason for custom fetcher: {reason}
Hints: {hints}
"""
        result = self._call_llm(prompt, model="sonnet")
        if not result:
            return None

        fixed = result.strip()
        fixed = re.sub(r"^```python\s*\n?", "", fixed)
        fixed = re.sub(r"\n?```\s*$", "", fixed)

        if "def fetch(" not in fixed:
            return None

        return fixed

    def _call_llm(self, prompt: str, model: str = "haiku") -> str:
        """Call Claude CLI and return the text result."""
        cmd = [
            self._claude_path, "-p",
            "--model", model,
            "--output-format", "json",
            "--permission-mode", "bypassPermissions",
            "--no-session-persistence",
        ]

        try:
            result = subprocess.run(
                cmd, input=prompt, capture_output=True, text=True, timeout=90,
            )
            if result.returncode != 0:
                logger.error("LLM call failed: %s", result.stderr[:300])
                return ""

            outer = json.loads(result.stdout)
            return outer.get("result", "")

        except Exception as e:
            logger.error("LLM call error: %s", e)
            return ""
