#!/usr/bin/env python3
"""Run the mind-loop worker — processes queued links using Claude Code CLI.

Usage:
    # Process all pending items once:
    mind-loop-run

    # Process a specific URL:
    mind-loop-run https://www.3blue1brown.com/topics/linear-algebra

    # Run as a continuous loop:
    mind-loop-run --loop
"""

import argparse
import sys

from mind_loop import config
from mind_loop.comprehension import ClaudeCodeComprehension
from mind_collector.fetcher import Fetcher
from mind_loop.queue import LinkQueue
from mind_vault.vault import Vault
from mind_loop.worker import Worker


def main():
    parser = argparse.ArgumentParser(description="mind-loop worker")
    parser.add_argument("url", nargs="?", help="URL to process directly (skip queue)")
    parser.add_argument("--loop", action="store_true", help="Run continuously")
    parser.add_argument("--model", default="opus", help="Claude model (default: opus)")
    args = parser.parse_args()

    config.setup_logging()

    # Ensure directories exist
    config.LOOP_DIR.mkdir(parents=True, exist_ok=True)
    config.VAULT_DIR.mkdir(parents=True, exist_ok=True)
    (config.VAULT_DIR / "_index").mkdir(exist_ok=True)
    (config.VAULT_DIR / "sources").mkdir(exist_ok=True)

    vault = Vault(config.VAULT_DIR)
    queue = LinkQueue(config.DB_PATH)
    fetcher = Fetcher()
    comprehension = ClaudeCodeComprehension(model=args.model)

    worker = Worker(
        vault=vault,
        queue=queue,
        fetcher=fetcher,
        comprehension=comprehension,
    )

    if args.url:
        # Process a single URL directly
        item = queue.add(args.url)
        if item is None:
            print(f"URL already in queue: {args.url}")
            sys.exit(1)
        print(f"Queued: {args.url} (id={item.id})")
        print("Processing...")
        # Drain queue — playlists expand into multiple items
        count = 0
        while worker.process_one():
            count += 1
        print(f"Done ({count} item(s) processed). Check the vault:")
        for topic, count in vault.list_topics().items():
            print(f"  {topic}: {count} note(s)")
    elif args.loop:
        worker.run_loop()
    else:
        # Process all pending items
        count = 0
        while worker.process_one():
            count += 1
        if count == 0:
            print("Queue empty — nothing to process.")
        else:
            print(f"Processed {count} item(s).")


if __name__ == "__main__":
    main()
