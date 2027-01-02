from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from signalbrief.models import SourceDocument


@dataclass
class SearchPlan:
    topic: str
    queries: list[str]


def build_search_plan(topic: str) -> SearchPlan:
    return SearchPlan(
        topic,
        [
            f"{topic} {suffix}"
            for suffix in (
                "earnings results operating metrics",
                "risk factors disclosures",
                "customer demand outlook",
            )
        ],
    )


def archives() -> dict[str, list[SourceDocument]]:
    data = json.loads(Path(__file__).with_name("archives.json").read_text(encoding="utf8"))
    return {k: [SourceDocument(**s) for s in v] for k, v in data.items()}


def dedupe(sources: list[SourceDocument]) -> list[SourceDocument]:
    seen_urls = set()
    seen_docs = set()
    result = []
    for source in sources:
        u = urlsplit(str(source.url))
        pairs = [
            (k, v)
            for k, v in parse_qsl(u.query, keep_blank_values=True)
            if not k.lower().startswith("utm_") and k.lower() not in {"gclid", "fbclid"}
        ]
        key = urlunsplit((u.scheme, u.netloc, u.path.rstrip("/"), urlencode(sorted(pairs)), ""))
        text = " ".join(source.content.casefold().split())
        if key in seen_urls or text in seen_docs:
            continue
        seen_docs.add(text)
        seen_urls.add(key)
        result.append(source)
    return result


class TavilySearchProvider:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or os.getenv("TAVILY_API_KEY", "")

    def search(self, query: str, max_results: int = 4) -> list[SourceDocument]:
        if not self.api_key:
            raise ValueError("Set TAVILY_API_KEY to run a live search.")
        from tavily import TavilyClient

        response = TavilyClient(api_key=self.api_key).search(
            query=query,
            search_depth="advanced",
            include_answer=False,
            include_raw_content=False,
            max_results=max_results,
            timeout=12,
        )
        documents = []
        for item in response.get("results", []):
            if not isinstance(item, dict):
                continue
            try:
                documents.append(
                    SourceDocument(
                        title=item.get("title"),
                        url=item.get("url"),
                        content=item.get("content") or item.get("snippet"),
                        published_at=item.get("published_date"),
                    )
                )
            except ValueError:
                continue
        return documents


def collect_sources(plan: SearchPlan) -> tuple[list[SourceDocument], list[str]]:
    provider = TavilySearchProvider()
    if not provider.api_key:
        raise ValueError("Set TAVILY_API_KEY to run a live search.")
    sources = []
    warnings = []
    for i, query in enumerate(plan.queries, 1):
        try:
            batch = provider.search(query)
        except Exception:
            # Provider exceptions can include credentials. Never echo them into the brief.
            warnings.append(f"Search {i} failed.")
            continue
        if not batch:
            warnings.append(f"Search {i} returned no usable results.")
        sources.extend(batch)
    if not sources:
        raise ValueError("No live sources returned. Check the key, connection and query.")
    return dedupe(sources)[:12], warnings
