"""Background worker — fetch, comprehend, write loop."""

import logging
import time

from mind_vault.vault import Vault
from mind_loop.queue import LinkQueue

logger = logging.getLogger("mind_loop.worker")


class Worker:
    """Orchestrates the ingest pipeline: fetch -> comprehend -> write to vault."""

    def __init__(self, vault: Vault, queue: LinkQueue, fetcher, comprehension):
        self.vault = vault
        self.queue = queue
        self.fetcher = fetcher
        self.comprehension = comprehension
        self._crawler = None
        self._registry = None
        self._evolver = None

    @property
    def crawler(self):
        """Lazy-init smart crawler."""
        if self._crawler is None:
            from mind_collector.crawler import SmartCrawler
            self._crawler = SmartCrawler()
        return self._crawler

    @property
    def registry(self):
        """Lazy-init fetcher registry."""
        if self._registry is None:
            from mind_collector.fetcher_registry import FetcherRegistry
            self._registry = FetcherRegistry()
        return self._registry

    @property
    def evolver(self):
        """Lazy-init fetcher evolver."""
        if self._evolver is None:
            from mind_collector.fetcher_evolver import FetcherEvolver
            self._evolver = FetcherEvolver(self.registry)
        return self._evolver

    def _update_activity(self, item_id: int, activity: str):
        """Update queue item activity for frontend display."""
        try:
            self.queue.update_activity(item_id, activity)
        except Exception:
            pass  # Non-critical, don't break processing

    def process_one(self) -> bool:
        """Pick next pending item, fetch, comprehend, write to vault.

        Returns True if an item was processed (success or failure), False if queue was empty.
        """
        item = self.queue.next_pending()
        if item is None:
            return False

        logger.info("Processing %s (id=%s)", item.url, item.id)
        self._update_activity(item.id, "Processing...")

        # Step 0: Expand playlists into individual videos
        if self.fetcher.is_playlist_url(item.url):
            self._update_activity(item.id, "Expanding playlist...")
            try:
                videos = self.fetcher.expand_playlist(item.url)
                logger.info("Expanded playlist into %d videos", len(videos))
                for video in videos:
                    self.queue.add(video["url"], tags=item.tags, title=video["title"])
                    logger.info("  Queued: %s (%s)", video["title"], video["url"])
                self._update_activity(item.id, f"Expanded into {len(videos)} videos")
                self.queue.mark_done(item.id)
                return True
            except Exception as e:
                logger.error("Playlist expansion failed for %s: %s", item.url, e)
                self.queue.mark_failed(item.id, str(e))
                return True

        # Step 1: Check for custom fetcher first
        from mind_collector.fetcher import ContentType
        content_type = self.fetcher.detect_type(item.url)

        custom_fetcher = self.registry.get_fetcher_for_url(item.url)
        if custom_fetcher:
            self._update_activity(item.id, f"Using evolved fetcher: {custom_fetcher['description'][:60]}")
            logger.info("Using custom fetcher for %s: %s", item.url, custom_fetcher["description"])
            result = self.registry.run_custom_fetcher(item.url, custom_fetcher)
            if result.get("success"):
                fetch_text = result["text"]
                fetch_truncated = False
            else:
                logger.warning("Custom fetcher failed for %s: %s, falling back", item.url, result.get("error"))
                custom_fetcher = None  # Fall through to default

        if not custom_fetcher:
            if content_type == ContentType.ARTICLE:
                # Smart crawl for websites
                self._update_activity(item.id, "Smart crawling site...")
                try:
                    crawl_result = self.crawler.crawl(item.url)
                    fetch_text = crawl_result["text"]
                    fetch_truncated = False
                    self._update_activity(
                        item.id,
                        f"Crawled {crawl_result['pages_crawled']} pages"
                    )
                    logger.info(
                        "Smart crawl: %d pages, strategy=%s",
                        crawl_result["pages_crawled"], crawl_result["strategy"],
                    )
                except Exception as e:
                    logger.warning("Smart crawl failed for %s, falling back: %s", item.url, e)
                    self._update_activity(item.id, "Fetching page...")
                    result = self.fetcher.fetch(item.url)
                    if not result.success:
                        self.queue.mark_failed(item.id, result.error)
                        return True
                    fetch_text = result.text
                    fetch_truncated = result.truncated
            else:
                # YouTube, PDF, etc.
                self._update_activity(item.id, f"Fetching {content_type.value}...")
                result = self.fetcher.fetch(item.url)
                if not result.success:
                    logger.warning("Fetch failed for %s: %s", item.url, result.error)
                    self.queue.mark_failed(item.id, result.error)
                    return True
                fetch_text = result.text
                fetch_truncated = result.truncated

        # Step 2: Evolve fetcher if needed (only for articles without custom fetcher)
        if content_type == ContentType.ARTICLE and not custom_fetcher:
            try:
                evolve_result = self.evolver.evaluate_and_evolve(
                    url=item.url,
                    default_text=fetch_text,
                    on_status=lambda msg: self._update_activity(item.id, f"🧬 {msg}"),
                )
                if evolve_result["evolved"]:
                    fetch_text = evolve_result["text"]
                    self._update_activity(
                        item.id,
                        f"🧬 Evolved fetcher for {evolve_result['pattern']}"
                    )
                    logger.info("Fetcher evolved for %s", item.url)
            except Exception as e:
                logger.warning("Fetcher evolution failed for %s: %s", item.url, e)
                # Non-fatal, continue with default text

        # Step 3: Get vault context for comprehension
        self._update_activity(item.id, "Comprehending content...")
        vault_context = self.vault.get_vault_context()

        # Step 4: Comprehend
        try:
            notes, source = self.comprehension.comprehend(fetch_text, vault_context, item.url)
        except Exception as e:
            logger.error("Comprehension failed for %s: %s", item.url, e)
            self.queue.mark_failed(item.id, str(e))
            return True

        # Step 5: Write notes (dedup/enrich)
        self._update_activity(item.id, f"Writing {len(notes)} notes...")
        for note in notes:
            if self.vault.note_exists(note.title):
                logger.info("Enriching existing note: %s", note.title)
                self.vault.enrich_note(note.title, note.content)
            else:
                logger.info("Writing new note: %s", note.title)
                self.vault.write_note(note)

        # Step 6: Write source
        source.truncated = fetch_truncated
        self.vault.write_source(source)

        # Step 7: Mark done
        self._update_activity(item.id, f"Done — {len(notes)} notes generated")
        self.queue.mark_done(item.id)
        logger.info("Done processing %s", item.url)
        return True

    def run_loop(self, poll_interval: int = 30) -> None:
        """Continuously process items, sleeping when queue is empty."""
        logger.info("Worker starting, poll_interval=%ss", poll_interval)
        while True:
            processed = self.process_one()
            if not processed:
                logger.debug("Queue empty, sleeping %ss", poll_interval)
                time.sleep(poll_interval)
