"""X/Twitter session persistence — thin wrapper around browser-cookie-jar package.

All session logic lives in the standalone browser-cookie-jar package.
This module re-exports the X handler API for backward compatibility.
"""

from browser_cookie_jar.handlers.x import XHandler

_handler = XHandler()

has_session = _handler.has_session
get_state_path = _handler.get_state_path
clear_session = _handler.clear_session
login = _handler.login
save_session_state = _handler.store.save

__all__ = [
    "clear_session",
    "get_state_path",
    "has_session",
    "login",
    "save_session_state",
]
