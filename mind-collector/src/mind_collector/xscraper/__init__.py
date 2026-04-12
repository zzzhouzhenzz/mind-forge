"""xscraper — X/Twitter content scraper using Playwright.

Scrapes profiles, individual posts, and threads from X.com without
requiring API access. Auto-detects URL type (profile vs post vs thread)
and dispatches accordingly. Optionally follows links in posts.
"""

from mind_collector.xscraper.models import XPost, XProfile, XThread
from mind_collector.xscraper.scraper import XScraper

__all__ = ["XScraper", "XPost", "XProfile", "XThread"]
