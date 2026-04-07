"""Tests for background worker."""

from unittest.mock import MagicMock, patch
from mind_loop.worker import Worker
from mind_vault.models import Note, Source
from mind_loop.models import QueueItem, QueueStatus


def make_mock_deps(tmp_vault, tmp_db):
    """Create mock dependencies for the worker."""
    from mind_vault.vault import Vault
    from mind_loop.queue import LinkQueue

    vault = Vault(tmp_vault)
    queue = LinkQueue(tmp_db)
    fetcher = MagicMock()
    fetcher.is_playlist_url.return_value = False
    comprehension = MagicMock()
    return vault, queue, fetcher, comprehension


def test_process_one_success(tmp_vault, tmp_db):
    vault, queue, fetcher, comprehension = make_mock_deps(tmp_vault, tmp_db)

    fetcher.fetch.return_value = MagicMock(
        success=True, text="Article text", title="Test", source_type="article", truncated=False,
    )
    comprehension.comprehend.return_value = (
        [Note(title="Concept A", tags=["test"], content="...", topic="misc")],
        Source(url="https://example.com", title="Test", source_type="article", concept_notes=["Concept A"]),
    )

    queue.add("https://example.com", tags=["test"])
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
    processed = worker.process_one()

    assert processed is True
    assert queue.list_by_status(QueueStatus.DONE)
    assert (tmp_vault / "misc" / "concept-a.md").exists()


def test_process_one_fetch_failure(tmp_vault, tmp_db):
    vault, queue, fetcher, comprehension = make_mock_deps(tmp_vault, tmp_db)

    fetcher.fetch.return_value = MagicMock(success=False, error="404 not found")

    queue.add("https://example.com")
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
    processed = worker.process_one()

    assert processed is True  # item was processed (failed)
    assert queue.list_by_status(QueueStatus.FAILED)


def test_process_one_empty_queue(tmp_vault, tmp_db):
    vault, queue, fetcher, comprehension = make_mock_deps(tmp_vault, tmp_db)
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
    processed = worker.process_one()
    assert processed is False  # nothing to process


def test_process_one_dedup_enriches(tmp_vault, tmp_db):
    vault, queue, fetcher, comprehension = make_mock_deps(tmp_vault, tmp_db)

    # Pre-existing note in vault
    vault.write_note(Note(title="Concept A", tags=["old"], content="Old content", topic="misc"))

    fetcher.fetch.return_value = MagicMock(
        success=True, text="text", title="T", source_type="article", truncated=False,
    )
    comprehension.comprehend.return_value = (
        [Note(title="Concept A", tags=["new"], content="New content", topic="misc")],
        Source(url="https://example.com", title="T", source_type="article", concept_notes=["Concept A"]),
    )

    queue.add("https://example.com")
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
    worker.process_one()

    content = vault.read_note("Concept A")
    assert "Old content" in content
    assert "New content" in content


def test_process_one_playlist_expands(tmp_vault, tmp_db):
    """Playlist URLs are expanded into individual videos and queued."""
    vault, queue, fetcher, comprehension = make_mock_deps(tmp_vault, tmp_db)

    fetcher.is_playlist_url.return_value = True
    fetcher.expand_playlist.return_value = [
        {"id": "vid1", "title": "Video 1", "url": "https://www.youtube.com/watch?v=vid1"},
        {"id": "vid2", "title": "Video 2", "url": "https://www.youtube.com/watch?v=vid2"},
    ]

    queue.add("https://www.youtube.com/playlist?list=PLabc", tags=["math"])
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)
    processed = worker.process_one()

    assert processed is True
    # Original playlist item should be marked done
    assert queue.list_by_status(QueueStatus.DONE)
    # Two new items should be pending
    pending = queue.list_by_status(QueueStatus.PENDING)
    assert len(pending) == 2
    assert pending[0].url == "https://www.youtube.com/watch?v=vid1"
    assert pending[1].url == "https://www.youtube.com/watch?v=vid2"
