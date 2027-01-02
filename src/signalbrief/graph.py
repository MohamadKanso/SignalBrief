"""Explicit, mutually exclusive source modes. Only live searches use the network."""

from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from signalbrief.extraction import (
    DOWNSIDE,
    UPSIDE,
    build_summary,
    extract_metrics,
    score_sentiment,
    signals,
)
from signalbrief.models import (
    AgentEvent,
    Briefing,
    EvidenceSnippet,
    ExtractedFact,
    Metric,
    Signal,
    SourceDocument,
)
from signalbrief.rag import EvidenceIndex
from signalbrief.search import SearchPlan, archives, build_search_plan, collect_sources, dedupe


class State(TypedDict, total=False):
    topic: str
    mode: str
    archive: str
    dates: list[str] | None
    sources: list[SourceDocument]
    plan: SearchPlan
    warnings: list[str]
    matches: list[EvidenceSnippet]
    metrics: list[Metric]
    risks: list[Signal]
    opportunities: list[Signal]
    executive_summary: str
    events: list[AgentEvent]


def plan(s: State):
    return {
        "plan": build_search_plan(s["topic"]) if s["mode"] == "live" else SearchPlan(s["topic"], [])
    }


def gather(s: State):
    if s["mode"] == "live":
        sources, warnings = collect_sources(s["plan"])
        return {"sources": sources, "warnings": warnings}
    if s["mode"] == "archive":
        docs = archives().get(s["archive"], [])
        if not docs:
            raise ValueError("Choose NVIDIA or Microsoft.")
        dates = s["dates"]
        if dates is not None:
            docs = [doc for doc in docs if doc.published_at in dates]
            if not docs or len(docs) != len(dates):
                raise ValueError("Select valid release dates from the archive.")
        return {"sources": docs}
    return {"sources": dedupe(s["sources"])}


def retrieve(s: State):
    matches = EvidenceIndex(s["sources"]).search(s["topic"])
    if s["mode"] == "archive":
        order = {src.url: i for i, src in enumerate(s["sources"])}
        matches.sort(key=lambda e: (order[e.source_url], e.start))
    return {"matches": matches}


def extract(s: State):
    return {"metrics": extract_metrics(s["matches"])}


def analyse(s: State):
    return {
        "risks": signals(s["matches"], DOWNSIDE),
        "opportunities": signals(s["matches"], UPSIDE),
    }


def write(s: State):
    return {"executive_summary": build_summary(s["matches"], s["metrics"], s["mode"] == "archive")}


def traced(step, label):
    def execute(s: State):
        start = perf_counter()
        result = step(s)
        event = AgentEvent(
            agent=label,
            status="partial" if result.get("warnings") else "complete",
            detail=", ".join(f"{len(v)} {k}" for k, v in result.items() if isinstance(v, list))
            or s["mode"],
            latency_ms=round((perf_counter() - start) * 1000),
        )
        return {**result, "events": [*s["events"], event]}

    return execute


def build_graph():
    graph = StateGraph(State)
    previous = START
    for step, label in [
        (plan, "Planner"),
        (gather, "Search Agent"),
        (retrieve, "Reader / RAG Agent"),
        (extract, "Extraction Agent"),
        (analyse, "Risk / Opportunity Agent"),
        (write, "Briefing Writer"),
    ]:
        name = "step_" + step.__name__
        graph.add_node(name, traced(step, label))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, END)
    return graph.compile()


GRAPH = build_graph()


def run_briefing(
    topic: str,
    *,
    sources: list[SourceDocument] | None = None,
    archive: str | None = None,
    live: bool = False,
    dates: list[str] | None = None,
) -> Briefing:
    topic = topic.strip()
    if not 1 <= len(topic) <= 300:
        raise ValueError("Enter a question of 1 to 300 characters.")
    if sum([sources is not None, archive is not None, live]) != 1:
        raise ValueError("Choose exactly one source mode.")
    if dates is not None and archive is None:
        raise ValueError("Release dates require an archive.")
    if sources is not None and not 1 <= len(sources) <= 12:
        raise ValueError("Supply 1 to 12 sources.")
    mode = "live" if live else "provided" if sources is not None else "archive"
    s = GRAPH.invoke(
        {
            "topic": topic,
            "mode": mode,
            "sources": sources or [],
            "archive": archive or "",
            "dates": dates,
            "events": [],
            "warnings": [],
        }
    )
    return Briefing(
        topic=topic,
        mode=mode,
        generated_at=datetime.now(timezone.utc),
        queries=s["plan"].queries,
        executive_summary=s["executive_summary"],
        key_facts=[ExtractedFact(fact=e.quote, evidence=e) for e in s["matches"]],
        sentiment=score_sentiment(s["risks"], s["opportunities"]),
        agent_events=s["events"],
        **{k: s[k] for k in ("metrics", "risks", "opportunities", "sources", "warnings")},
    )
