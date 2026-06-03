# vibe_search

Bootstrap a topic map + source queue from just a topic name. You give it a bare string like `"quantitative trading"`; it gives you a two-level topic tree populated with 2-3 candidate source URLs per leaf subtopic, each URL verified against the live web (not pulled from LLM training data).

This is the missing first step before `mind-loop` can ingest — it answers "what are the useful sources to feed in?" when the user only knows the topic name.

## Pipeline

1. **Skeleton fetch** — pull Wikipedia's `Outline_of_*`, `List_of_*_topics`, `Glossary_of_*`, or the main article for the topic. Extract H2/H3 headings as structural scaffolding.
2. **LLM + live web search** — call Claude (`claude-opus-4-7`, adaptive thinking) with Anthropic's server-side `web_search` tool. The model uses the Wikipedia skeleton as a grounded starting point, then verifies and fills in sources live. The model is instructed to mix classics, recent material, and reference sources.
3. **Structured output** — the model returns JSON matching `VibeSearchPlan`. The plan renders as readable markdown (topic tree with annotated URLs).
4. **Apply (optional)** — write stub notes into mind-vault (one per leaf subtopic) and POST each source URL to mind-loop's `/api/links` queue.

## Usage

```python
from mind_collector.vibe_search import discover, apply_plan

plan = discover("quantitative trading")
print(plan.to_markdown())

# Wire it into mind-loop + mind-vault:
from mind_vault import Vault
apply_plan(plan, vault=Vault(), mind_loop_url="http://localhost:8484")
```

CLI:

```bash
python -m mind_collector.vibe_search "quantitative trading" --apply \
    --loop http://localhost:8484
```

## Configuration

| Env var | Default | Purpose |
|---------|---------|---------|
| `ANTHROPIC_API_KEY` | — | Required for Claude + web_search |
| `VIBE_SEARCH_MODEL` | `claude-opus-4-7` | Model override |
| `MIND_LOOP_URL` | — | If set, `apply_plan` submits here |
| `MIND_LOOP_API_KEY` | — | Passed as `X-API-Key` |

## Not in v1

- Adaptive-depth expansion (`deepen(topic)` — see `TODO.md`)
- Incremental refresh of stale plans
- De-duplication against what's already in the vault
