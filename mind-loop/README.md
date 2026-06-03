# Mind Loop

Knowledge ingestion orchestrator. Accepts URLs via API or CLI, fetches content, runs LLM comprehension to extract atomic concepts, and stores them in a mind-vault. Answers questions over the vault using a full RAG pipeline.

## Architecture

```
User → mind-loop API/CLI
         ↓
       mind-collector (fetch + extract)
         ↓
       Claude (comprehend → atomic notes)
         ↓
       mind-vault (store + index)
         ↓
       /api/query → hybrid search → rerank → Claude → grounded answer
```

## Install

```bash
pip install -e .
```

Requires `mind-vault` and `mind-collector` as dependencies (editable installs in the same workspace).

## API server

```bash
export MIND_LOOP_API_KEY="your-key"
mind-loop-api
# → http://0.0.0.0:8484
```

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/links` | Submit a URL for ingestion |
| GET | `/api/links` | List queued items (filter by status) |
| GET | `/api/status` | Queue status counts |
| POST | `/api/query` | Ask a question over the vault |

### Query endpoint

`POST /api/query` runs the full RAG pipeline:

1. **Query rewriting** — Claude rewrites the question into keywords, paraphrases, and entities
2. **Hybrid search** — BM25 (FTS5) + dense vector retrieval, fused via Reciprocal Rank Fusion
3. **Cross-encoder reranking** — ms-marco-MiniLM second-stage scoring
4. **Graph expansion** — 1-hop wikilink neighbor walk from top hits
5. **Prompt assembly + Claude** — grounded answer with `[[citation]]` links

```bash
curl -X POST http://localhost:8484/api/query \
  -H "X-API-Key: your-key" \
  -H "Content-Type: application/json" \
  -d '{"question": "how does RAG reduce hallucination?"}'
```

Response:

```json
{
  "answer": "RAG reduces hallucination by grounding LLM answers in [[Retrieval-Augmented Generation|retrieved passages]]...",
  "citations": ["Retrieval-Augmented Generation", "LLM Hallucination"],
  "model": "claude-opus-4-6"
}
```

## CLI

```bash
mind-loop-run                    # process queued links
mind-loop-api                    # start the API server
```

## RAG pipeline details

### Retrieval

- **BM25**: SQLite FTS5 full-text index, auto-built on first query
- **Dense vectors**: sentence-transformers `all-MiniLM-L6-v2` (384-dim), flat cosine similarity
- **Hybrid fusion**: Reciprocal Rank Fusion (k=60) over BM25 and dense ranks
- **Chunking**: H2/H3 heading splits with tiny-section coalescing and windowed fallback (450 words max, 50 word overlap)

### Reranking

Cross-encoder `ms-marco-MiniLM-L-6-v2` re-scores the top 50 candidates, keeps top 12. Disabled gracefully if the model isn't available.

### Evaluation

Built-in eval harness with labeled queries measuring recall@k, precision@k, and MRR:

```bash
pytest tests/test_eval.py -v
```

## Configuration

| Env var | Default | Description |
|---------|---------|-------------|
| `MIND_LOOP_API_KEY` | (none) | API authentication key |
| `ANTHROPIC_API_KEY` | (none) | Claude API key |
| `MIND_LOOP_RERANKER_MODEL` | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Reranker model (set empty to disable) |

## Development

```bash
pip install -e ".[dev]"
pytest
```
