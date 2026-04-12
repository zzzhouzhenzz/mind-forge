"""X/Twitter session persistence — login once, reuse cookies.

Saves Playwright browser storage state (cookies + localStorage) to
~/.mind-collector/x-session/state.json after a manual login. All
subsequent headless scrapes load this state so X sees a logged-in
browser without needing credentials or automation of the login flow.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SESSION_DIR = Path.home() / ".mind-collector" / "x-session"
STATE_FILE = SESSION_DIR / "state.json"


def has_session() -> bool:
    """Check if a saved X session exists."""
    return STATE_FILE.exists()


def get_state_path() -> Path | None:
    """Return the path to the saved state file, or None."""
    return STATE_FILE if STATE_FILE.exists() else None


def save_session_state(state: dict) -> None:
    """Persist browser storage state to disk."""
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    logger.info("X session saved to %s", STATE_FILE)


def clear_session() -> None:
    """Delete the saved session."""
    if STATE_FILE.exists():
        STATE_FILE.unlink()
        logger.info("X session cleared")


def login() -> None:
    """Launch a visible browser for manual X login.

    Opens x.com/login in a non-headless Chromium window. The user logs
    in manually (handles 2FA, CAPTCHAs, etc). Once logged in and the
    home feed loads, the browser state is saved and the window closes.
    """
    from playwright.sync_api import sync_playwright

    print("Opening X login page in a browser window...")
    print("Log in manually. The window will close automatically once you're logged in.")
    print("(This handles 2FA, CAPTCHAs, etc — we never see your password.)")
    print()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.goto("https://x.com/login", wait_until="domcontentloaded")

        # Wait for the user to complete login — detected by landing on
        # the home feed or any non-login page. Poll every 2s, timeout
        # after 5 minutes.
        print("Waiting for login to complete...")
        try:
            page.wait_for_url(
                lambda url: "x.com" in url and "/login" not in url and "/i/flow" not in url,
                timeout=300000,
            )
        except Exception:
            print("Login timed out (5 min). Try again with: XScraper.login()")
            browser.close()
            return

        # Give the page a moment to settle and set all cookies
        page.wait_for_timeout(3000)

        # Save the full browser state
        state = context.storage_state()
        save_session_state(state)

        browser.close()

    print(f"Session saved to {STATE_FILE}")
    print("All future scrapes will use this session automatically.")
