"""Tests for content fetcher."""

from unittest.mock import patch, MagicMock
from mind_collector.fetcher import Fetcher, ContentType, FetchResult


def test_detect_type_article():
    assert Fetcher.detect_type("https://example.com/blog/post") == ContentType.ARTICLE


def test_detect_type_pdf():
    assert Fetcher.detect_type("https://example.com/paper.pdf") == ContentType.PDF


def test_detect_type_youtube():
    assert Fetcher.detect_type("https://www.youtube.com/watch?v=abc123") == ContentType.YOUTUBE
    assert Fetcher.detect_type("https://youtu.be/abc123") == ContentType.YOUTUBE


def test_detect_type_x_post():
    assert Fetcher.detect_type("https://x.com/user/status/123") == ContentType.X_POST
    assert Fetcher.detect_type("https://twitter.com/user") == ContentType.X_POST


def test_detect_type_unsupported():
    assert Fetcher.detect_type("https://example.com/image.png") == ContentType.UNSUPPORTED
    assert Fetcher.detect_type("https://instagram.com/user") == ContentType.UNSUPPORTED


def test_fallback_when_trafilatura_fails():
    """When trafilatura returns None for a normal URL, fall back to httpx + BS4."""
    with patch("mind_collector.fetcher.trafilatura") as mock_traf, \
         patch("mind_collector.fetcher.httpx") as mock_httpx:
        mock_traf.fetch_url.return_value = "<html><body><p>Content</p></body></html>"
        mock_traf.extract.return_value = None  # trafilatura fails
        mock_response = MagicMock()
        mock_response.text = "<html><body><p>Fallback content</p></body></html>"
        mock_response.status_code = 200
        mock_httpx.get.return_value = mock_response
        fetcher = Fetcher()
        result = fetcher.fetch("https://example.com/article")
        assert result.success
        assert "Fallback content" in result.text


def test_fetch_article_success():
    with patch("mind_collector.fetcher.trafilatura") as mock_traf:
        mock_traf.fetch_url.return_value = "<html>content</html>"
        mock_traf.extract.return_value = "Extracted article text"
        mock_traf.extract_metadata.return_value = MagicMock(title="Test Article", author="Author")
        fetcher = Fetcher()
        result = fetcher.fetch("https://example.com/article")
        assert result.success
        assert result.text == "Extracted article text"
        assert result.title == "Test Article"


def test_fetch_article_failure():
    with patch("mind_collector.fetcher.trafilatura") as mock_traf:
        mock_traf.fetch_url.return_value = None
        fetcher = Fetcher()
        result = fetcher.fetch("https://example.com/broken")
        assert not result.success
        assert result.error


def test_fetch_youtube_success():
    with patch("mind_collector.fetcher.YouTubeTranscriptApi") as mock_yt_cls:
        mock_snippet_1 = MagicMock()
        mock_snippet_1.text = "Hello world"
        mock_snippet_2 = MagicMock()
        mock_snippet_2.text = "Second line"
        mock_transcript = MagicMock()
        mock_transcript.snippets = [mock_snippet_1, mock_snippet_2]
        mock_yt_cls.return_value.fetch.return_value = mock_transcript
        fetcher = Fetcher()
        result = fetcher.fetch("https://www.youtube.com/watch?v=abc123")
        assert result.success
        assert "Hello world" in result.text


def test_fetch_unsupported_type():
    fetcher = Fetcher()
    result = fetcher.fetch("https://instagram.com/user/post/123")
    assert not result.success
    assert "unsupported" in result.error.lower()


def test_truncate_long_content():
    fetcher = Fetcher(max_length=100)
    with patch("mind_collector.fetcher.trafilatura") as mock_traf:
        mock_traf.fetch_url.return_value = "<html>x</html>"
        mock_traf.extract.return_value = "x" * 200
        mock_traf.extract_metadata.return_value = MagicMock(title="Long", author=None)
        result = fetcher.fetch("https://example.com/long")
        assert result.success
        assert len(result.text) == 100
        assert result.truncated


def test_fetch_retries_on_failure():
    """Fetcher retries 3x with backoff before marking as failed."""
    with patch("mind_collector.fetcher.trafilatura") as mock_traf:
        mock_traf.fetch_url.side_effect = [None, None, None]  # fail 3 times
        fetcher = Fetcher()
        result = fetcher.fetch("https://example.com/flaky")
        assert not result.success
        assert mock_traf.fetch_url.call_count == 3


def test_youtube_video_id_extraction():
    """Correctly extract video IDs from various YouTube URL formats."""
    assert Fetcher._extract_video_id("https://www.youtube.com/watch?v=abc123") == "abc123"
    assert Fetcher._extract_video_id("https://youtu.be/abc123") == "abc123"
    assert Fetcher._extract_video_id("https://youtube.com/embed/abc123") == "abc123"


def test_is_playlist_url():
    """Detect YouTube playlist URLs correctly."""
    # Pure playlist URLs
    assert Fetcher.is_playlist_url("https://www.youtube.com/playlist?list=PLZHQObOWTQDPD3MizzM2xVFitgF8hE_ab")
    assert Fetcher.is_playlist_url("https://youtube.com/playlist?list=PLabc123")

    # Video URLs with playlist context — these should NOT be treated as playlists
    assert not Fetcher.is_playlist_url("https://www.youtube.com/watch?v=abc123&list=PLxyz")

    # Regular video URLs
    assert not Fetcher.is_playlist_url("https://www.youtube.com/watch?v=abc123")
    assert not Fetcher.is_playlist_url("https://youtu.be/abc123")

    # Non-YouTube URLs
    assert not Fetcher.is_playlist_url("https://example.com/playlist?list=abc")


def test_expand_playlist():
    """expand_playlist returns video entries from yt-dlp output."""
    import json
    mock_output = "\n".join([
        json.dumps({"id": "vid1", "title": "Video 1"}),
        json.dumps({"id": "vid2", "title": "Video 2"}),
    ])
    with patch("mind_collector.fetcher.subprocess.run") as mock_run, \
         patch("mind_collector.fetcher.shutil.which", return_value="/usr/bin/yt-dlp"):
        mock_run.return_value = MagicMock(returncode=0, stdout=mock_output, stderr="")
        videos = Fetcher.expand_playlist("https://www.youtube.com/playlist?list=PLabc")
        assert len(videos) == 2
        assert videos[0]["id"] == "vid1"
        assert videos[0]["url"] == "https://www.youtube.com/watch?v=vid1"
        assert videos[1]["title"] == "Video 2"


def test_expand_playlist_no_ytdlp():
    """expand_playlist raises if yt-dlp is not installed."""
    import pytest
    from pathlib import Path
    with patch("mind_collector.fetcher.shutil.which", return_value=None), \
         patch.object(Path, "exists", return_value=False):
        with pytest.raises(RuntimeError, match="yt-dlp is required"):
            Fetcher.expand_playlist("https://www.youtube.com/playlist?list=PLabc")
