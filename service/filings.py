"""Live SEC research. A separate typed graph for structured, annual disclosure data."""

from __future__ import annotations

import gzip
import json
import os
import re
from datetime import date, datetime, timezone
from pathlib import Path
from threading import Lock
from time import monotonic, perf_counter, sleep
from typing import TypedDict
from urllib.request import Request, urlopen

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

DIRECTORY = json.loads(Path(__file__).with_name("tickers.json").read_text())
REVENUE = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
)
TAGS = {
    "revenue": REVENUE,
    "operating": ("OperatingIncomeLoss",),
    "profit": ("NetIncomeLoss",),
    "research": ("ResearchAndDevelopmentExpense",),
}


class Unsupported(ValueError):
    """Do not substitute older years, another issuer or an unrelated measure."""


class Annual(BaseModel):
    start: date
    end: date
    revenue: int = Field(gt=0)
    operating: int | None = None
    profit: int | None = None
    research: int | None = None
    tags: dict[str, str]


class State(TypedDict, total=False):
    ticker: str
    cik: int
    name: str
    url: str
    data: dict
    retrieved: str
    cached: bool
    accession: str
    filed: str
    period_end: str
    link: str
    years: list[dict]
    calculations: dict
    trace: list[dict]
    summary: str


def resolve(s: State):
    ticker = s["ticker"]
    if ticker not in DIRECTORY:
        raise Unsupported("Unknown ticker. Choose a company from the directory.")
    cik, name = DIRECTORY[ticker]
    return {
        "cik": cik,
        "name": name,
        "url": f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
    }


# Cache only compressed SEC inputs, never the output of the graph.
_cache = {}
_lock = Lock()
_next_request = 0.0


def fetch(url):
    global _next_request
    with _lock:
        item = _cache.get(url)
        cached = item is not None and monotonic() - item[0] < 900
        if not cached:
            sleep(max(0, _next_request - monotonic()))
            _next_request = monotonic() + 0.2
            payload = download(url)
            item = (monotonic(), datetime.now(timezone.utc).isoformat(), payload)
            if len(_cache) >= 12:
                _cache.pop(next(iter(_cache)))
            _cache[url] = item
    return json.loads(gzip.decompress(item[2])), item[1], cached


def download(url):
    contact = os.environ["SEC_CONTACT"].strip()
    request = Request(
        url, headers={"User-Agent": f"SignalBrief research {contact}", "Accept": "application/json"}
    )
    with urlopen(request, timeout=14) as response:
        payload = response.read(40_000_000)
        if len(payload) >= 40_000_000:
            raise Unsupported("This issuer exceeds the demo filing size limit.")
        json.loads(payload)
        return gzip.compress(payload, compresslevel=1)


def collect(s: State):
    raw, retrieved, cached = fetch(s["url"])
    if int(raw["cik"]) != s["cik"]:
        raise Unsupported("The filing issuer did not match the selected ticker.")
    return {"retrieved": retrieved, "cached": cached, "data": raw["facts"].get("us-gaap", {})}


def filing(s: State):
    # Choose the latest annual period BEFORE checking available metrics.
    candidates = [
        (r["end"], r["filed"], r["accn"])
        for fact in s["data"].values()
        for r in fact["units"].get("USD", [])
        if r.get("form") == "10-K" and r.get("fp") == "FY"
    ]
    if not candidates:
        raise Unsupported("No annual US GAAP 10-K in USD for this issuer. Try another company.")
    end, filed, acc = max(candidates)
    if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", acc):
        raise Unsupported("Invalid filing reference.")
    link = (
        f"https://www.sec.gov/Archives/edgar/data/{s['cik']}/{acc.replace('-', '')}/{acc}-index.htm"
    )
    return {"accession": acc, "filed": filed, "period_end": end, "link": link}


def extract(s: State):
    # Keep matched period boundaries and a single revenue definition throughout.
    facts = {}
    for tags in TAGS.values():
        for tag in tags:
            series = {}
            for row in s["data"].get(tag, {}).get("units", {}).get("USD", []):
                if (
                    row.get("form") != "10-K"
                    or row.get("fp") != "FY"
                    or row.get("accn") != s["accession"]
                    or not row.get("start")
                ):
                    continue
                key = (date.fromisoformat(row["start"]), date.fromisoformat(row["end"]))
                if 350 <= (key[1] - key[0]).days <= 378:
                    series.setdefault(key, set()).add(row["val"])
            facts[tag] = {k: next(iter(v)) for k, v in series.items() if len(v) == 1}
    for tag in REVENUE:
        periods = sorted(facts[tag], key=lambda pair: pair[1])
        if not periods or periods[-1][1].isoformat() != s["period_end"]:
            continue
        selected = [periods[-1]]
        for key in reversed(periods[:-1]):
            if (selected[0][0] - key[1]).days == 1 and len(selected) < 3:
                selected.insert(0, key)
        if len(selected) >= 2:
            break
    else:
        raise Unsupported(
            "No comparable full years of revenue in the latest 10-K. Try another issuer."
        )
    years = []
    for key in selected:
        values = {"revenue": facts[tag][key]}
        used = {"revenue": tag}
        for name, tags in TAGS.items():
            if name != "revenue" and key in facts[tags[0]]:
                values[name] = facts[tags[0]][key]
                used[name] = tags[0]
        years.append(Annual(start=key[0], end=key[1], tags=used, **values).model_dump(mode="json"))
    return {"years": years}


def analyse(s: State):
    years = s["years"]
    before, after = years[-2:]
    growth = [
        100 * (b["revenue"] - a["revenue"]) / a["revenue"]
        for a, b in zip(years, years[1:], strict=False)
    ]
    margins = [
        100 * y["operating"] / y["revenue"] if y["operating"] is not None else None for y in years
    ]
    change = None if None in margins[-2:] else margins[-1] - margins[-2]
    return {
        "calculations": {
            "growth": growth,
            "margins": margins,
            "margin_change": change,
            "revenue_change": after["revenue"] - before["revenue"],
        }
    }


def write(s: State):
    calc = s["calculations"]
    rate = calc["growth"][-1]

    def direction(x):
        return "rose" if x > 0 else "fell" if x < 0 else "held steady"

    summary = (
        f"{s['ticker']} revenue {direction(rate)}"
        + (f" {abs(rate):.1f}%" if rate else "")
        + " year over year."
    )
    change = calc["margin_change"]
    if change is not None:
        summary += f" Operating margin {direction(change)}" + (
            f" by {abs(change):.1f} percentage points." if change else "."
        )
    return {"summary": summary}


def traced(step, label):
    def wrapped(s: State):
        start = perf_counter()
        result = step(s)
        event = {"step": label, "ms": round((perf_counter() - start) * 1000, 2)}
        return {**result, "trace": [*s["trace"], event]}

    return wrapped


def build():
    graph = StateGraph(State)
    previous = START
    for fn, label in [
        (resolve, "Identify issuer"),
        (collect, "Fetch SEC facts"),
        (filing, "Select latest 10-K"),
        (extract, "Match fiscal years"),
        (analyse, "Calculate changes"),
        (write, "Write brief"),
    ]:
        node = "run_" + fn.__name__
        graph.add_node(node, traced(fn, label))
        graph.add_edge(previous, node)
        previous = node
    graph.add_edge(previous, END)
    return graph.compile()


GRAPH = build()


def run(ticker: str):
    result = GRAPH.invoke({"ticker": ticker, "trace": []})
    result.pop("data")
    return {**result, "generated": datetime.now(timezone.utc).isoformat()}
