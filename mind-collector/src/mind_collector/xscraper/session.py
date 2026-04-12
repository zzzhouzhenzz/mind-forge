"""X/Twitter session persistence — thin wrapper around x-session package.

All session logic lives in the standalone x-session package.
This module re-exports the API for backward compatibility.
"""

from x_session import (
    clear_session,
    get_state_path,
    has_session,
    login,
    save_session_state,
)

__all__ = [
    "clear_session",
    "get_state_path",
    "has_session",
    "login",
    "save_session_state",
]
