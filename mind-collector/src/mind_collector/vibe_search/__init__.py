"""vibe-search — bootstrap a topic map + source queue from just a topic name.

Given a bare topic string, produce a two-level topic tree populated with
candidate source URLs (verified via live web search, not LLM memory).

Example:
    from mind_collector.vibe_search import discover, apply_plan
    plan = discover("quantitative trading")
    print(plan.to_markdown())
    apply_plan(plan, mind_loop_url="http://localhost:8484")
"""

from mind_collector.vibe_search.apply import ApplyReport, apply_plan
from mind_collector.vibe_search.discover import discover
from mind_collector.vibe_search.plan import Source, Topic, VibeSearchPlan
from mind_collector.vibe_search.skeletons import Skeleton, fetch_skeleton

__all__ = [
    "discover",
    "apply_plan",
    "ApplyReport",
    "VibeSearchPlan",
    "Topic",
    "Source",
    "Skeleton",
    "fetch_skeleton",
]
