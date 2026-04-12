"""Tests for the link handler — strategy triage, t.co unwrapping, dedup."""

from unittest.mock import MagicMock, patch

import pytest

from mind_collector.fetcher import FetchResult
from mind_collector.xscraper.link_handler import LinkHandler, unwrap_tco


class TestUnwrapTco:
    def test_non_tco_passthrough(self):
        assert unwrap_tco("https://example.com") == "https://example.com"

    @patch("mind_collector.xscraper.link_handler.httpx.head")
    def test_tco_follows_redirect(self, mock_head):
        mock_resp = MagicMock()
        mock_resp.url = "https://real-destination.com/article"
        mock_head.return_value = mock_resp
        result = unwrap_tco("https://t.co/abc123")
        assert result == "https://real-destination.com/article"
        mock_head.assert_called_once()

    @patch("mind_collector.xscraper.link_handler.httpx.head", side_effect=Exception("timeout"))
    def test_tco_failure_returns_original(self, mock_head):
        result = unwrap_tco("https://t.co/abc123")
        assert result == "https://t.co/abc123"


class TestLinkHandlerStrategy:
    def test_invalid_strategy_raises(self):
        with pytest.raises(ValueError, match="Unknown link strategy"):
            LinkHandler(strategy="aggressive")

    def test_none_strategy_returns_empty(self):
        handler = LinkHandler(strategy="none")
        results = handler.fetch_links(["https://example.com", "https://other.com"])
        assert results == []

    @patch("mind_collector.xscraper.link_handler.Fetcher")
    def test_basic_strategy_calls_fetcher(self, MockFetcher):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = FetchResult(
            success=True, text="Article text", title="Title", source_type="article",
        )
        MockFetcher.return_value = mock_fetcher

        handler = LinkHandler(strategy="basic")
        handler._fetcher = mock_fetcher
        results = handler.fetch_links(["https://example.com/article"])
        assert len(results) == 1
        assert results[0].success is True
        mock_fetcher.fetch.assert_called_once_with("https://example.com/article")

    @patch("mind_collector.xscraper.link_handler.Fetcher")
    def test_dedup_across_calls(self, MockFetcher):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = FetchResult(success=True, text="x")
        MockFetcher.return_value = mock_fetcher

        handler = LinkHandler(strategy="basic")
        handler._fetcher = mock_fetcher
        handler.fetch_links(["https://example.com"])
        handler.fetch_links(["https://example.com"])
        # Second call should be deduped
        assert mock_fetcher.fetch.call_count == 1

    @patch("mind_collector.xscraper.link_handler.Fetcher")
    def test_reset_seen_clears_dedup(self, MockFetcher):
        mock_fetcher = MagicMock()
        mock_fetcher.fetch.return_value = FetchResult(success=True, text="x")
        MockFetcher.return_value = mock_fetcher

        handler = LinkHandler(strategy="basic")
        handler._fetcher = mock_fetcher
        handler.fetch_links(["https://example.com"])
        handler.reset_seen()
        handler.fetch_links(["https://example.com"])
        assert mock_fetcher.fetch.call_count == 2

    def test_empty_urls_returns_empty(self):
        handler = LinkHandler(strategy="basic")
        assert handler.fetch_links([]) == []
