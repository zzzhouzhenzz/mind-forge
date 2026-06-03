"""Tests for SQLite link queue."""

from mind_loop.queue import LinkQueue
from mind_loop.models import QueueStatus
import pytest


def test_add_link(tmp_db):
    q = LinkQueue(tmp_db)
    item = q.add("https://example.com", tags=["test"])
    assert item.id is not None
    assert item.status == QueueStatus.PENDING


def test_add_duplicate_url_within_window(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://example.com")
    result = q.add("https://example.com")
    assert result is None  # rejected as duplicate


def test_add_empty_url_raises(tmp_db):
    q = LinkQueue(tmp_db)
    with pytest.raises(ValueError):
        q.add("")


def test_next_pending(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://a.com")
    q.add("https://b.com")
    item = q.next_pending()
    assert item is not None
    assert item.url == "https://a.com"
    assert item.status == QueueStatus.PROCESSING


def test_next_pending_empty_queue(tmp_db):
    q = LinkQueue(tmp_db)
    assert q.next_pending() is None


def test_mark_done(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://example.com")
    item = q.next_pending()
    q.mark_done(item.id)
    assert q.get(item.id).status == QueueStatus.DONE


def test_mark_failed(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://example.com")
    item = q.next_pending()
    q.mark_failed(item.id, error="404 not found")
    result = q.get(item.id)
    assert result.status == QueueStatus.FAILED
    assert result.error == "404 not found"


def test_list_all(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://a.com")
    q.add("https://b.com")
    items = q.list_all()
    assert len(items) == 2


def test_list_by_status(tmp_db):
    q = LinkQueue(tmp_db)
    q.add("https://a.com")
    q.add("https://b.com")
    q.next_pending()  # marks a.com as processing
    pending = q.list_by_status(QueueStatus.PENDING)
    assert len(pending) == 1
    assert pending[0].url == "https://b.com"
