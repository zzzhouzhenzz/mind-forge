# Mind Collector

Content fetching and extraction library for the mind-loop ecosystem. Downloads and parses URLs — articles, PDFs, YouTube videos, X/Twitter posts — with intelligent fallbacks and LLM-driven adaptation.

## Install

```bash
pip install -e .
playwright install chromium  # for X/Twitter scraping
```

## Usage

```python
from mind_collector import Fetcher

fetcher = Fetcher()

# Articles (trafilatura + BS4 fallback)
result = fetcher.fetch("https://example.com/article")
print(result.text, result.title)

# YouTube transcripts
result = fetcher.fetch("https://youtube.com/watch?v=abc123")

# PDFs
result = fetcher.fetch("https://example.com/paper.pdf")

# X/Twitter — profiles, posts, threads
result = fetcher.fetch("https://x.com/RedDogT3", max_posts=20)
result = fetcher.fetch("https://x.com/user/status/123456")
```

All methods return a `FetchResult(success, text, title, source_type, error, truncated)`.

## X/Twitter Scraping (xscraper)

Playwright-based scraper that works without API access. Auto-detects URL type:

- **Profile** (`x.com/user`) — infinite scroll, configurable `max_posts` and `since` time bound
- **Post** (`x.com/user/status/id`) — single post extraction with "See more" expansion
- **Thread** — auto-detected when a post page has consecutive same-author replies

```python
from mind_collector.xscraper import XScraper

scraper = XScraper(link_strategy="smart", headless=True)

# Profile scrape
profile = scraper.scrape("https://x.com/RedDogT3", max_posts=50)
print(profile.handle, profile.bio, len(profile.posts))

# Single post
post = scraper.scrape("https://x.com/user/status/123")
print(post.text, post.metrics, post.linked_urls)
```

### Link strategies

When posts contain URLs, xscraper can fetch linked content:

| Strategy | Behavior |
|----------|----------|
| `"none"` | Keep URLs in metadata, don't fetch |
| `"basic"` | `Fetcher.fetch()` for each link |
| `"smart"` | SmartCrawler for articles, Fetcher for YouTube/PDFs, xscraper recursion for X links |

### Structured data

`XPost`, `XThread`, `XProfile` carry rich metadata (author, timestamp, metrics, media, linked URLs, quote posts). Call `.to_fetch_result()` for the standard `FetchResult` interface.

## Advanced features

### LLM-driven fetcher evolution

When default extraction fails, the evolver asks Claude to write a custom fetcher for that site:

```python
from mind_collector.fetcher_evolver import FetcherEvolver
evolver = FetcherEvolver()
result = evolver.evolve("https://tricky-site.com/article")
```

### Smart crawler

LLM-guided multi-page crawling — analyzes a landing page and picks which links to follow:

```python
from mind_collector.crawler import SmartCrawler
crawler = SmartCrawler()
result = crawler.crawl("https://blog.example.com")
```

## Configuration

| Env var | Default | Description |
|---------|---------|-------------|
| `MAX_CONTENT_LENGTH` | 100,000 chars | Truncation limit |
| `FETCH_RETRIES` | 3 | Retry attempts per URL |

## Development

```bash
pip install -e ".[dev]"
playwright install chromium
pytest
```
