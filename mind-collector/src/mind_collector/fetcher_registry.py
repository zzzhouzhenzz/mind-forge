"""Registry of custom fetchers — stores LLM-generated fetch code per domain/pattern."""

import importlib.util
import json
import logging
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path
from urllib.parse import urlparse

from mind_collector import config

logger = logging.getLogger(__name__)

FETCHERS_DIR = config.COLLECTOR_DIR / "fetchers"
REGISTRY_FILE = FETCHERS_DIR / "registry.json"

# Template that custom fetcher code gets wrapped in for execution
_RUNNER_TEMPLATE = textwrap.dedent("""\
    import json
    import sys

    # --- Custom fetcher code ---
    {code}
    # --- End custom fetcher code ---

    if __name__ == "__main__":
        url = sys.argv[1]
        try:
            result = fetch(url)
            # Validate result shape
            assert isinstance(result, dict), "fetch() must return a dict"
            assert "text" in result, "result must have 'text' key"
            assert isinstance(result["text"], str), "'text' must be a string"
            assert len(result["text"].strip()) > 0, "'text' must not be empty"
            print(json.dumps({{
                "success": True,
                "text": result["text"],
                "title": result.get("title", ""),
            }}))
        except Exception as e:
            print(json.dumps({{"success": False, "error": str(e)}}))
""")


class FetcherRegistry:
    """Manages custom fetcher plugins stored as Python code on disk."""

    def __init__(self):
        FETCHERS_DIR.mkdir(parents=True, exist_ok=True)
        self._registry = self._load_registry()

    def _load_registry(self) -> dict:
        """Load registry.json mapping domain patterns to fetcher metadata."""
        if REGISTRY_FILE.exists():
            try:
                return json.loads(REGISTRY_FILE.read_text())
            except (json.JSONDecodeError, OSError):
                logger.warning("Corrupt registry.json, starting fresh")
        return {}

    def _save_registry(self):
        """Persist registry to disk."""
        REGISTRY_FILE.write_text(json.dumps(self._registry, indent=2))

    def get_fetcher_for_url(self, url: str) -> dict | None:
        """Look up a custom fetcher for this URL.

        Returns dict with 'pattern', 'file', 'description' or None.
        """
        domain = urlparse(url).netloc
        path = urlparse(url).path

        for pattern, meta in self._registry.items():
            # Match by domain or domain+path prefix
            if domain == pattern or domain.endswith("." + pattern):
                return meta
            if pattern.startswith("/") and path.startswith(pattern):
                # Path-based pattern (e.g., "/blog/")
                if domain == meta.get("domain"):
                    return meta

        return None

    def run_custom_fetcher(self, url: str, fetcher_meta: dict) -> dict:
        """Execute a custom fetcher in a subprocess sandbox.

        Returns {"success": True, "text": "...", "title": "..."} or
                {"success": False, "error": "..."}.
        """
        fetcher_file = FETCHERS_DIR / fetcher_meta["file"]
        if not fetcher_file.exists():
            return {"success": False, "error": f"Fetcher file not found: {fetcher_file}"}

        code = fetcher_file.read_text()
        return self._run_code(code, url)

    def test_fetcher_code(self, code: str, url: str) -> dict:
        """Test a fetcher code string against a URL in sandbox.

        Returns {"success": True, "text": "...", "title": "..."} or
                {"success": False, "error": "..."}.
        """
        return self._run_code(code, url)

    def register(self, pattern: str, code: str, description: str, domain: str = ""):
        """Save a custom fetcher to the registry.

        Args:
            pattern: Domain or path pattern to match (e.g., "medium.com").
            code: Python source code with a `fetch(url) -> dict` function.
            description: Human-readable description of what this fetcher does.
            domain: Associated domain (for path-based patterns).
        """
        # Sanitize filename
        safe_name = pattern.replace(".", "_").replace("/", "_").strip("_")
        filename = f"{safe_name}.py"
        filepath = FETCHERS_DIR / filename

        filepath.write_text(code)
        self._registry[pattern] = {
            "file": filename,
            "description": description,
            "domain": domain or pattern,
            "pattern": pattern,
        }
        self._save_registry()
        logger.info("Registered custom fetcher for '%s': %s", pattern, description)

    def list_fetchers(self) -> dict:
        """Return the registry for inspection."""
        return dict(self._registry)

    def _run_code(self, code: str, url: str) -> dict:
        """Run fetcher code in an isolated subprocess."""
        # Indent the code to fit inside the template
        indented = textwrap.indent(code, "    ")
        runner = _RUNNER_TEMPLATE.format(code=indented)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(runner)
            tmp_path = f.name

        try:
            result = subprocess.run(
                [sys.executable, tmp_path, url],
                capture_output=True, text=True, timeout=30,
            )
            if result.returncode != 0:
                stderr = result.stderr[:500]
                return {"success": False, "error": f"Process failed: {stderr}"}

            try:
                return json.loads(result.stdout)
            except json.JSONDecodeError:
                return {"success": False, "error": f"Invalid output: {result.stdout[:300]}"}

        except subprocess.TimeoutExpired:
            return {"success": False, "error": "Fetcher timed out (30s)"}
        finally:
            Path(tmp_path).unlink(missing_ok=True)
