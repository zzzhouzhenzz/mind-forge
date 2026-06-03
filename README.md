# mind-forge

Monorepo combining three components of the mind system:

| Directory | Purpose |
|-----------|---------|
| `mind-vault/` | Database — storage, vector index, hybrid retrieval |
| `mind-collector/` | Source search — scraping, ingestion, vibe search |
| `mind-loop/` | Compute — async workers, reranker, job queue |

## Structure

Each component is a self-contained Python package with its own `pyproject.toml` and `src/` layout. All original git history is preserved per-subdirectory.

## Development

```bash
# Install a component
cd mind-vault && pip install -e .

# Run its tests
cd mind-vault && pytest

# Same for mind-collector, mind-loop
```
