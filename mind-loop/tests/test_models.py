"""Tests for mind-loop queue models."""

from mind_loop.models import QueueItem, QueueStatus
import pytest


def test_queue_item_status_transitions():
    item = QueueItem(url="https://example.com", tags=["test"])
    assert item.status == QueueStatus.PENDING
    item.status = QueueStatus.PROCESSING
    assert item.status == QueueStatus.PROCESSING


def test_queue_item_rejects_empty_url():
    with pytest.raises(ValueError):
        QueueItem(url="", tags=[])
