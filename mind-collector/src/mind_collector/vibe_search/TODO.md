# vibe_search — backlog

## Optimization after v1 lands

- **Switch default to shallow + adaptive depth.** v1 ships with a two-level tree (~150 URLs) to verify quality. Once that's known-good, flip the default to shallow (~8–15 topics × 3–5 sources) and add a `deepen(topic)` entry point that expands a single leaf into its own subtree on demand. Rationale: most runs don't need the full two-level blast; let the caller pull depth where they care.
