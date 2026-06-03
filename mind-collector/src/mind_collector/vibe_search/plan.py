"""Data model for a vibe-search discovery plan."""

from dataclasses import dataclass, field


@dataclass
class Source:
    """A candidate URL plus why it's worth ingesting."""
    url: str
    title: str = ""
    kind: str = ""            # "classic" | "recent" | "reference" | "community" | "paper" | ""
    rationale: str = ""       # 1 sentence explaining why it's on the list


@dataclass
class Topic:
    """A topic node. Leaves have sources; non-leaves have subtopics."""
    name: str
    description: str = ""
    subtopics: list["Topic"] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return not self.subtopics


@dataclass
class VibeSearchPlan:
    """The full plan produced by vibe_search.discover()."""
    topic: str
    skeleton_summary: str = ""
    topics: list[Topic] = field(default_factory=list)
    notes: str = ""  # free-form operator commentary from the LLM

    def iter_sources(self):
        """Walk the tree yielding (topic_path, source) pairs."""
        def _walk(node: Topic, path: list[str]):
            here = path + [node.name]
            for s in node.sources:
                yield here, s
            for child in node.subtopics:
                yield from _walk(child, here)
        for top in self.topics:
            yield from _walk(top, [])

    def url_count(self) -> int:
        return sum(1 for _ in self.iter_sources())

    def to_markdown(self) -> str:
        lines = [f"# Vibe-search plan: {self.topic}", ""]
        if self.skeleton_summary:
            lines += ["## Skeleton", "", self.skeleton_summary, ""]
        lines += [f"## Topic tree ({len(self.topics)} top topics, {self.url_count()} URLs)", ""]
        for top in self.topics:
            lines.append(f"### {top.name}")
            if top.description:
                lines.append(f"_{top.description}_")
            lines.append("")
            for sub in top.subtopics:
                lines.append(f"- **{sub.name}** — {sub.description}" if sub.description else f"- **{sub.name}**")
                for src in sub.sources:
                    tag = f" _[{src.kind}]_" if src.kind else ""
                    lines.append(f"    - [{src.title or src.url}]({src.url}){tag}")
                    if src.rationale:
                        lines.append(f"      - {src.rationale}")
            for src in top.sources:
                tag = f" _[{src.kind}]_" if src.kind else ""
                lines.append(f"- [{src.title or src.url}]({src.url}){tag}")
                if src.rationale:
                    lines.append(f"  - {src.rationale}")
            lines.append("")
        if self.notes:
            lines += ["## Notes", "", self.notes, ""]
        return "\n".join(lines)

    @classmethod
    def from_dict(cls, topic: str, data: dict) -> "VibeSearchPlan":
        """Build a plan from the JSON shape produced by the LLM."""
        def _mk_source(d: dict) -> Source:
            return Source(
                url=d.get("url", ""),
                title=d.get("title", ""),
                kind=d.get("kind", ""),
                rationale=d.get("rationale", ""),
            )
        def _mk_topic(d: dict) -> Topic:
            return Topic(
                name=d.get("name", ""),
                description=d.get("description", ""),
                subtopics=[_mk_topic(s) for s in d.get("subtopics", [])],
                sources=[_mk_source(s) for s in d.get("sources", [])],
            )
        return cls(
            topic=topic,
            skeleton_summary=data.get("skeleton_summary", ""),
            topics=[_mk_topic(t) for t in data.get("topics", [])],
            notes=data.get("notes", ""),
        )
