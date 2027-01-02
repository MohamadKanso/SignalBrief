import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from signalbrief import Briefing, run_briefing
from signalbrief.models import SourceDocument
from signalbrief.replay import read_inputs
from signalbrief.search import TavilySearchProvider, archives, dedupe


def note(content, url="https://example.org/results"):
    return SourceDocument(title="Report", content=content, url=url)


@pytest.mark.parametrize(
    "name,question,values,change",
    [
        (
            "NVIDIA",
            "How did data centre revenue change?",
            ["$35.6 billion", "$39.1 billion", "$41.1 billion"],
            "up $5.5 billion",
        ),
        ("NVIDIA", "Data center growth", ["93%", "73%", "56%"], "down 37 percentage points"),
        ("Microsoft", "Azure growth", ["31%", "33%", "39%"], "up 8 percentage points"),
        (
            "Microsoft",
            "operating income",
            ["$31.7 billion", "$32.0 billion", "$34.3 billion"],
            "up $2.6 billion",
        ),
    ],
)
def test_archive(name, question, values, change):
    b = run_briefing(question, archive=name)
    assert len(b.agent_events) == 6
    assert not b.queries
    assert [m.value for m in b.metrics] == values
    assert change in b.executive_summary
    assert len(b.sources) == len(b.key_facts) == 3
    assert Briefing.model_validate_json(b.model_dump_json()) == b


def test_evidence():
    doc = note("🚀 Revenue rose to £1,200.50.\nCosts fell by 2.75%. Costs recovered by 50 bps.")
    b = run_briefing("costs", sources=[doc])
    assert [m.value for m in b.metrics] == ["2.75%", "50 bps"]
    assert b.sentiment.label == "Mixed"
    for f in b.key_facts:
        assert doc.content[f.evidence.start : f.evidence.end] == f.fact
    assert run_briefing("revenue", sources=[doc]).metrics[0].value == "£1,200.50"


def test_unrelated():
    b = run_briefing("Data center headcount", archive="NVIDIA")
    assert not (b.metrics or b.key_facts or b.risks or b.opportunities)
    assert "No matching evidence" in b.executive_summary


@pytest.mark.parametrize("field", ["quote", "start", "source_title"])
def test_tampering(field):
    data = run_briefing("margin", archive="NVIDIA").model_dump()
    data["metrics"][0]["evidence"][field] = 0 if field == "start" else "invented"
    with pytest.raises(ValidationError):
        Briefing.model_validate(data)


def test_dedupe():
    d = note("Hi")
    assert dedupe(
        [
            d,
            note("Other", "https://example.org/results/?utm_source=x#jump"),
            note(" hi ", "https://example.org/2"),
        ]
    ) == [d]


@pytest.mark.parametrize(
    "opts", [{}, {"archive": "X"}, {"sources": []}, {"archive": "Microsoft", "live": True}]
)
def test_modes(opts):
    with pytest.raises(ValueError):
        run_briefing("revenue", **opts)


def test_live(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    with pytest.raises(ValueError, match="TAVILY_API_KEY"):
        run_briefing("cost", live=True)
    monkeypatch.setenv("TAVILY_API_KEY", "SECRET")
    monkeypatch.setattr(TavilySearchProvider, "search", lambda *a: [])
    with pytest.raises(ValueError, match="No live sources"):
        run_briefing("cost", live=True)

    def mock(self, q):
        if "risk factors" in q:
            raise RuntimeError("SECRET")
        return [note("Cost fell 4%.")] if "demand" in q else []

    monkeypatch.setattr(TavilySearchProvider, "search", mock)
    b = run_briefing("cost", live=True)
    assert len(b.warnings) == 2 and "SECRET" not in b.model_dump_json()
    assert len(b.sources) == 1 and b.metrics[0].value == "4%"
    assert b.agent_events[1].status == "partial"


def test_replay():
    data = run_briefing("margin", archive="NVIDIA").model_dump(mode="json")
    data.update(mode="live", metrics=[], executive_summary="secret")
    topic, opts = read_inputs(json.dumps(data).encode())
    assert opts == {"archive": "NVIDIA"}
    assert len(run_briefing(topic, **opts).metrics) == 2
    data["sources"].reverse()
    assert read_inputs(json.dumps(data).encode())[1]["sources"] == archives()["NVIDIA"][::-1]
    with pytest.raises(ValueError):
        read_inputs(b'{"mode":"live"}')


def test_workbench():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(
        str(Path(__file__).resolve().parents[1] / "streamlit_app.py"), default_timeout=15
    ).run()
    app.button[0].click().run()
    assert not app.exception
    assert "5.5 billion" in app.text[0].value


def test_partial_number_is_not_a_citation():
    data = run_briefing("margin", archive="NVIDIA").model_dump()
    data["metrics"][0]["value"] = "0.5%"
    with pytest.raises(ValidationError):
        Briefing.model_validate(data)


def test_subset_replay():
    b = run_briefing("data center revenue", archive="NVIDIA", dates=["2025-05-28", "2025-08-27"])
    topic, opts = read_inputs(b.model_dump_json().encode())
    assert "up $2.0 billion" in b.executive_summary
    assert run_briefing(topic, **opts).executive_summary == b.executive_summary
    with pytest.raises(ValueError):
        run_briefing(topic, archive="NVIDIA", dates=["bad"])
