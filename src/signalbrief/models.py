"""The export contract. Offsets refer to Unicode characters in the saved text."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, model_validator

from signalbrief.rules import NUMBER


class SourceDocument(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    url: HttpUrl
    domain: str = ""
    content: str = Field(min_length=1, max_length=20000)
    published_at: str | None = None

    @model_validator(mode="after")
    def check_source(self):
        if (
            self.url.username
            or self.url.password
            or not self.content.strip()
            or not self.title.strip()
        ):
            raise ValueError("Provide a public link, title and non-empty text.")
        self.domain = self.url.host or ""
        return self


class AgentEvent(BaseModel):
    agent: str
    status: Literal["queued", "running", "complete", "partial"]
    detail: str
    latency_ms: int


class EvidenceSnippet(BaseModel):
    source_title: str
    source_url: HttpUrl
    quote: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    relevance: float = Field(ge=0)


class ExtractedFact(BaseModel):
    fact: str
    evidence: EvidenceSnippet


class Metric(BaseModel):
    label: str
    value: str
    source_title: str
    evidence: EvidenceSnippet


class Signal(BaseModel):
    title: str
    rationale: str
    evidence: EvidenceSnippet


class Sentiment(BaseModel):
    label: Literal["Negative", "Mixed", "Positive", "No signals"]
    score: float = Field(ge=-1, le=1)
    drivers: list[str]


class Briefing(BaseModel):
    topic: str
    mode: Literal["archive", "live", "provided"]
    generated_at: datetime
    executive_summary: str
    key_facts: list[ExtractedFact]
    metrics: list[Metric]
    risks: list[Signal]
    opportunities: list[Signal]
    sentiment: Sentiment
    sources: list[SourceDocument]
    agent_events: list[AgentEvent]
    warnings: list[str]
    queries: list[str]

    @model_validator(mode="after")
    def verify_citations(self):
        docs = {str(s.url): s for s in self.sources}
        for item in [*self.key_facts, *self.metrics, *self.risks, *self.opportunities]:
            e = item.evidence
            doc = docs.get(str(e.source_url))
            if (
                not doc
                or doc.title != e.source_title
                or e.end > len(doc.content)
                or not e.quote.strip()
                or doc.content[e.start : e.end] != e.quote
            ):
                raise ValueError("Citation does not match saved text.")
            if isinstance(item, Metric) and (
                item.value not in NUMBER.findall(e.quote) or item.source_title != doc.title
            ):
                raise ValueError("Uncited figure.")
            if isinstance(item, ExtractedFact) and item.fact != e.quote:
                raise ValueError("Uncited statement.")
            if isinstance(item, Signal) and item.rationale != e.quote:
                raise ValueError("Uncited signal.")
        return self
