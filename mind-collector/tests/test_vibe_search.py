"""Tests for vibe_search. LLM calls are stubbed — we only exercise the plumbing."""

import json
from types import SimpleNamespace

import pytest

from mind_collector.vibe_search import apply_plan, discover
from mind_collector.vibe_search.discover import _extract_json
from mind_collector.vibe_search.plan import Source, Topic, VibeSearchPlan
from mind_collector.vibe_search.skeletons import Skeleton, _extract_sections, _title_variants


# ----- plan shape ---------------------------------------------------------


def test_plan_from_dict_roundtrip():
    data = {
        "skeleton_summary": "overview",
        "notes": "caveats",
        "topics": [{
            "name": "Top",
            "description": "top desc",
            "subtopics": [{
                "name": "Sub",
                "description": "sub desc",
                "sources": [
                    {"url": "https://a.example/1", "title": "A", "kind": "classic",
                     "rationale": "foundational"},
                    {"url": "https://a.example/2", "title": "B", "kind": "recent",
                     "rationale": "2025 material"},
                ],
            }],
        }],
    }
    plan = VibeSearchPlan.from_dict("mytopic", data)
    assert plan.topic == "mytopic"
    assert plan.skeleton_summary == "overview"
    assert plan.notes == "caveats"
    assert len(plan.topics) == 1
    assert plan.topics[0].subtopics[0].sources[1].kind == "recent"
    assert plan.url_count() == 2

    md = plan.to_markdown()
    assert "mytopic" in md
    assert "https://a.example/1" in md
    assert "[classic]" in md


def test_plan_iter_sources_walks_deep():
    plan = VibeSearchPlan(topic="t", topics=[
        Topic(name="T1", subtopics=[
            Topic(name="S1", sources=[Source(url="u1")]),
            Topic(name="S2", sources=[Source(url="u2"), Source(url="u3")]),
        ]),
        Topic(name="T2", sources=[Source(url="u4")]),  # leaf top-level
    ])
    urls = [src.url for _, src in plan.iter_sources()]
    assert urls == ["u1", "u2", "u3", "u4"]


# ----- JSON extractor -----------------------------------------------------


def test_extract_json_fenced_block():
    text = "Some preamble\n```json\n{\"topics\": [], \"notes\": \"x\"}\n```\ntrailer"
    assert _extract_json(text) == {"topics": [], "notes": "x"}


def test_extract_json_bare_object():
    text = "Chatter before {\"a\": 1, \"b\": [1, 2]} chatter after"
    assert _extract_json(text) == {"a": 1, "b": [1, 2]}


def test_extract_json_raises_when_absent():
    with pytest.raises(ValueError):
        _extract_json("no json here at all")


# ----- skeletons ----------------------------------------------------------


def test_title_variants_handles_spaces_and_case():
    variants = _title_variants("quantitative trading")
    assert "Outline_of_Quantitative_trading" in variants
    assert "List_of_Quantitative_trading_topics" in variants


def test_extract_sections_strips_edit_and_skips_boilerplate():
    html = """
    <html><body>
      <h1>Widgets</h1>
      <p>Widgets are a concept widely studied in the science of whatnot and also various adjacent areas.</p>
      <h2>Introduction[edit]</h2>
      <h2>History</h2>
      <h3>Early era</h3>
      <h2>References</h2>
      <h2>See also</h2>
    </body></html>
    """
    title, sections, summary = _extract_sections(html)
    assert title == "Widgets"
    assert "Introduction" in sections
    assert "History" in sections
    assert "Early era" in sections
    assert "References" not in sections
    assert "See also" not in sections
    assert summary.startswith("Widgets are a concept")


# ----- discover (stubbed client) ------------------------------------------


class _FakeClient:
    def __init__(self, response_text: str):
        self.response_text = response_text
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        # Sanity-check the wiring
        assert kwargs["model"]  # non-empty
        assert any(t.get("type") == "web_search_20260209" for t in kwargs["tools"])
        assert kwargs["thinking"] == {"type": "adaptive"}
        block = SimpleNamespace(type="text", text=self.response_text)
        return SimpleNamespace(content=[block])


def test_discover_parses_model_output():
    payload = {
        "skeleton_summary": "a field",
        "notes": "",
        "topics": [{
            "name": "Core",
            "description": "",
            "subtopics": [{
                "name": "Basics",
                "description": "",
                "sources": [{"url": "https://ex.com/1", "title": "Basics 101",
                             "kind": "classic", "rationale": "r"}],
            }],
        }],
    }
    response_text = f"Here is your plan:\n```json\n{json.dumps(payload)}\n```"
    client = _FakeClient(response_text)
    plan = discover(
        "widgetology",
        client=client,
        skeleton=Skeleton(source_url="x", title="Widgetology", sections=["A"], summary="blurb"),
    )
    assert plan.topic == "widgetology"
    assert plan.url_count() == 1
    assert plan.topics[0].subtopics[0].sources[0].url == "https://ex.com/1"


def test_discover_gate_can_short_circuit():
    client = _FakeClient("should not be called")
    client.messages.create = lambda **kw: pytest.fail("gate should have blocked the call")
    plan = discover(
        "anything",
        client=client,
        skeleton=Skeleton(),
        gated=True,
        gate_callback=lambda skel, prompt: False,
    )
    assert plan.url_count() == 0
    assert "Declined" in plan.notes


# ----- apply --------------------------------------------------------------


class _FakeVault:
    def __init__(self):
        self.written = []

    def write_note(self, note):
        self.written.append(note)


class _FakeResp:
    def __init__(self, code): self.status_code = code


class _FakeHttpClient:
    def __init__(self): self.calls = []
    def post(self, url, json=None, headers=None):
        self.calls.append((url, json, headers))
        return _FakeResp(200)
    def close(self): pass


def test_apply_plan_writes_notes_and_submits_urls():
    plan = VibeSearchPlan(topic="t", topics=[
        Topic(name="T1", description="d", subtopics=[
            Topic(name="S1", sources=[
                Source(url="https://x/1", title="X1", kind="classic", rationale="because"),
                Source(url="https://x/2", title="X2", kind="recent", rationale=""),
            ]),
        ]),
    ])
    vault = _FakeVault()
    http = _FakeHttpClient()
    report = apply_plan(
        plan,
        vault=vault,
        mind_loop_url="http://loop.test",
        mind_loop_api_key="k",
        http_client=http,
    )
    assert report.notes_written == 1
    assert report.urls_submitted == 2
    assert report.urls_failed == 0
    assert vault.written[0].title.startswith("t:")
    assert "vibe-search" in vault.written[0].tags
    urls = [c[1]["url"] for c in http.calls]
    assert urls == ["https://x/1", "https://x/2"]
    assert http.calls[0][2]["X-API-Key"] == "k"


def test_apply_plan_no_vault_no_loop_is_safe():
    plan = VibeSearchPlan(topic="t", topics=[
        Topic(name="T", sources=[Source(url="https://x/1")]),
    ])
    report = apply_plan(plan)
    assert report.notes_written == 0
    assert report.urls_submitted == 0
