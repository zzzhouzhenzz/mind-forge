"""Integration test — full ingest pipeline with mocked Claude API."""

from unittest.mock import MagicMock, patch
import json
from mind_loop.queue import LinkQueue
from mind_collector.fetcher import Fetcher, ContentType
from mind_loop.comprehension import ClaudeComprehension
from mind_vault.vault import Vault
from mind_loop.worker import Worker
from mind_loop.models import QueueStatus

MOCK_RESPONSE = json.dumps({
    "concepts": [
        {
            "title": "Matrix Multiplication",
            "tags": ["linear-algebra", "math"],
            "aliases": ["matmul"],
            "content": "Matrix multiplication combines two matrices...",
            "topic": "linear-algebra",
            "links": [],
        },
        {
            "title": "Dot Product",
            "tags": ["linear-algebra", "math"],
            "aliases": ["inner product", "scalar product"],
            "content": "The dot product of two vectors...",
            "topic": "linear-algebra",
            "links": ["Matrix Multiplication"],
        },
    ],
    "source": {
        "title": "Linear Algebra Basics",
        "source_type": "article",
        "summary": "An introduction to fundamental linear algebra concepts.",
    }
})


def test_full_ingest_pipeline(tmp_vault, tmp_db):
    """End-to-end: add link → fetch → comprehend → vault has notes."""
    vault = Vault(tmp_vault)
    queue = LinkQueue(tmp_db)

    fetcher = MagicMock(spec=Fetcher)
    fetcher.is_playlist_url.return_value = False
    fetcher.detect_type.return_value = ContentType.ARTICLE
    fetcher.fetch.return_value = MagicMock(
        success=True,
        text="Linear algebra article text...",
        title="Linear Algebra Basics",
        source_type="article",
        truncated=False,
    )

    mock_client = MagicMock()
    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=MOCK_RESPONSE)]
    mock_client.messages.create.return_value = mock_message
    comprehension = ClaudeComprehension(client=mock_client)

    queue.add("https://example.com/linear-algebra", tags=["math"])
    worker = Worker(vault=vault, queue=queue, fetcher=fetcher, comprehension=comprehension)

    mock_crawler = MagicMock()
    mock_crawler.crawl.side_effect = Exception("no network in tests")
    worker._crawler = mock_crawler

    mock_registry = MagicMock()
    mock_registry.get_fetcher_for_url.return_value = None
    worker._registry = mock_registry

    worker.process_one()

    assert vault.note_exists("Matrix Multiplication")
    assert vault.note_exists("Dot Product")
    assert vault.note_exists("Dot Product")
    assert vault.read_note("matmul") is not None

    links = vault.follow_links("Dot Product")
    assert "Matrix Multiplication" in links

    assert (tmp_vault / "sources").iterdir().__next__()

    topics = vault.list_topics()
    assert "linear-algebra" in topics

    items = queue.list_by_status(QueueStatus.DONE)
    assert len(items) == 1
