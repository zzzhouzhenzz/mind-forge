"""Tests for xscraper data models and to_fetch_result formatting."""

from datetime import datetime, timezone

from mind_collector.xscraper.models import XPost, XProfile, XThread


def _make_post(**overrides) -> XPost:
    defaults = dict(
        post_id="123",
        author="testuser",
        display_name="Test User",
        text="Hello world",
        timestamp=datetime(2026, 4, 12, 10, 0, 0, tzinfo=timezone.utc),
        url="https://x.com/testuser/status/123",
    )
    defaults.update(overrides)
    return XPost(**defaults)


class TestXPost:
    def test_to_fetch_result_basic(self):
        post = _make_post()
        result = post.to_fetch_result()
        assert result.success is True
        assert result.source_type == "x_post"
        assert "@testuser" in result.text
        assert "Hello world" in result.text
        assert "Test User" in result.text

    def test_to_fetch_result_with_links(self):
        post = _make_post(linked_urls=["https://example.com", "https://other.com"])
        result = post.to_fetch_result()
        assert "https://example.com" in result.text
        assert "https://other.com" in result.text

    def test_to_fetch_result_with_media(self):
        post = _make_post(media_urls=["https://pbs.twimg.com/img1.jpg"])
        result = post.to_fetch_result()
        assert "img1.jpg" in result.text

    def test_to_fetch_result_with_quote(self):
        quote = _make_post(author="quoted_user", text="Original thought")
        post = _make_post(quote_post=quote)
        result = post.to_fetch_result()
        assert "Quoted @quoted_user" in result.text
        assert "Original thought" in result.text

    def test_title_truncates_long_text(self):
        post = _make_post(text="A" * 200)
        result = post.to_fetch_result()
        assert len(result.title) < 200


class TestXThread:
    def test_to_fetch_result(self):
        posts = [
            _make_post(post_id="1", text="Thread part 1"),
            _make_post(post_id="2", text="Thread part 2"),
            _make_post(post_id="3", text="Thread part 3"),
        ]
        thread = XThread(posts=posts, author="testuser")
        result = thread.to_fetch_result()
        assert result.success is True
        assert result.source_type == "x_thread"
        assert "Thread by @testuser" in result.title
        assert "[1/3]" in result.text
        assert "[3/3]" in result.text
        assert "Thread part 2" in result.text


class TestXProfile:
    def test_to_fetch_result(self):
        posts = [
            _make_post(post_id="1", text="First post"),
            _make_post(post_id="2", text="Second post"),
        ]
        profile = XProfile(
            handle="testuser",
            display_name="Test User",
            bio="I post things",
            posts=posts,
            scraped_at=datetime(2026, 4, 12, 12, 0, 0, tzinfo=timezone.utc),
        )
        result = profile.to_fetch_result()
        assert result.success is True
        assert result.source_type == "x_profile"
        assert "@testuser" in result.title
        assert "2 posts" in result.title
        assert "I post things" in result.text
        assert "First post" in result.text
        assert "Second post" in result.text
