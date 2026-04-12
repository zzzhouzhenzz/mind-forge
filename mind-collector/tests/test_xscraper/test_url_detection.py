"""Tests for URL type detection in Fetcher and XScraper."""

import pytest

from mind_collector.fetcher import ContentType, Fetcher
from mind_collector.xscraper.scraper import XScraper


class TestFetcherDetectsX:
    """Fetcher.detect_type should return X_POST for X/Twitter URLs."""

    @pytest.mark.parametrize("url", [
        "https://x.com/RedDogT3",
        "https://x.com/RedDogT3/status/1234567890",
        "https://twitter.com/someuser",
        "https://twitter.com/user/status/999",
        "https://www.x.com/user",
        "https://mobile.twitter.com/user/status/111",
    ])
    def test_x_urls_detected(self, url):
        assert Fetcher.detect_type(url) == ContentType.X_POST

    @pytest.mark.parametrize("url", [
        "https://example.com",
        "https://instagram.com/user",
        "https://youtube.com/watch?v=abc",
    ])
    def test_non_x_urls_not_x(self, url):
        assert Fetcher.detect_type(url) != ContentType.X_POST


class TestXScraperUrlType:
    """XScraper.detect_url_type classifies profile vs post."""

    @pytest.mark.parametrize("url,expected", [
        ("https://x.com/RedDogT3", "profile"),
        ("https://x.com/user123", "profile"),
        ("https://twitter.com/someone", "profile"),
        ("https://x.com/user/status/123456", "post"),
        ("https://twitter.com/user/status/789", "post"),
        ("https://x.com/i/flow/login", "unknown"),
    ])
    def test_url_type(self, url, expected):
        assert XScraper.detect_url_type(url) == expected

    def test_can_handle_x_urls(self):
        assert XScraper.can_handle("https://x.com/user")
        assert XScraper.can_handle("https://twitter.com/user")
        assert not XScraper.can_handle("https://example.com")
