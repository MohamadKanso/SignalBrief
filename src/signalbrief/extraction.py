"""Extract only what the matched text supports."""

import re
from decimal import Decimal

from signalbrief.models import EvidenceSnippet, Metric, Sentiment, Signal
from signalbrief.rules import NUMBER, RULES

DOWNSIDE = re.compile(
    r"\b(fell|declined|loss|charge|restrictions?|shortage|decreased|no \w+ sales)\b", re.I
)
UPSIDE = re.compile(r"\b(grew|increased|recovered|rose|improved)\b", re.I)


def extract_metrics(matches: list[EvidenceSnippet]) -> list[Metric]:
    metrics = []
    for e in matches:
        label = next(
            (v for p, v in RULES["series"].items() if e.quote.startswith(p)), "Reported figure"
        )
        for m in NUMBER.finditer(e.quote):
            metrics.append(Metric(label=label, value=m[0], source_title=e.source_title, evidence=e))
    return metrics


def signals(matches: list[EvidenceSnippet], pattern: re.Pattern) -> list[Signal]:
    return [
        Signal(title=m[0], rationale=e.quote, evidence=e)
        for e in matches
        if (m := pattern.search(e.quote))
    ]


def score_sentiment(down: list[Signal], up: list[Signal]) -> Sentiment:
    total = len(down) + len(up)
    return Sentiment(
        label="No signals"
        if not total
        else "Mixed"
        if down and up
        else "Negative"
        if down
        else "Positive",
        score=(len(up) - len(down)) / (total or 1),
        drivers=[s.title for s in down + up],
    )


def build_summary(matches: list[EvidenceSnippet], metrics: list[Metric], archive: bool) -> str:
    if not matches:
        return "No matching evidence. Try a different phrase or add sources."
    # Only compare known, chronologically ordered series with identical units.
    if (
        archive
        and len(metrics) == len(matches) > 1
        and len({m.label for m in metrics}) == 1
        and metrics[0].label != "Reported figure"
    ):
        values = [
            re.fullmatch(r"\$(\d+(?:\.\d+)?) billion|(\d+(?:\.\d+)?)%", m.value) for m in metrics
        ]
        if all(values) and len({v.lastindex for v in values}) == 1:
            numbers = [Decimal(v[1] or v[2]) for v in values]
            diff = numbers[-1] - numbers[0]
            change = (
                f"{abs(diff)} percentage points"
                if values[0][2]
                else "$" + str(abs(diff)) + " billion"
            )
            direction = "up" if diff > 0 else "down"
            comparison = f", {direction} {change}" if diff else ", unchanged"
            first, last = metrics[0], metrics[-1]
            return f"{first.label} went from {first.value} ({first.source_title}) to {last.value} ({last.source_title}){comparison}."
    return matches[0].quote
