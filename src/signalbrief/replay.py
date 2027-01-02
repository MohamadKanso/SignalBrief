"""Read saved input only. An export cannot request a network search."""

import json

from signalbrief.models import SourceDocument
from signalbrief.search import archives


def read_inputs(raw: bytes) -> tuple[str, dict]:
    if len(raw) > 5_000_000:
        raise ValueError("File too large.")
    try:
        data = json.loads(raw)
        topic = data["topic"]
        rows = data["sources"]
        if not isinstance(topic, str) or not isinstance(rows, list) or not 1 <= len(rows) <= 12:
            raise ValueError()
        sources = [SourceDocument.model_validate(row) for row in rows]
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise ValueError("Choose a valid SignalBrief JSON file.") from exc
    for name, docs in archives().items():
        if sources == docs:
            return topic, {"archive": name}
        if sources == [doc for doc in docs if doc in sources]:
            return topic, {"archive": name, "dates": [s.published_at for s in sources]}
    return topic, {"sources": sources}
