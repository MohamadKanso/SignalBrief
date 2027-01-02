"""Sentence retrieval with exact offsets and explicit abstention."""

from signalbrief.models import EvidenceSnippet, SourceDocument
from signalbrief.rules import SENTENCE, tokens


class EvidenceIndex:
    def __init__(self, sources: list[SourceDocument]):
        self.rows = [
            (src, m, tokens(m[0])) for src in sources for m in SENTENCE.finditer(src.content)
        ]

    def search(self, topic: str, k: int = 12) -> list[EvidenceSnippet]:
        terms = tokens(topic)
        if not terms or k < 1:
            return []
        ranked = []
        for src, m, words in self.rows:
            needed = terms - tokens(src.title) or terms
            hits = len(needed & words)
            if hits != len(needed):
                continue
            ranked.append(
                EvidenceSnippet(
                    source_title=src.title,
                    source_url=src.url,
                    quote=m[0],
                    start=m.start(),
                    end=m.end(),
                    relevance=hits / (len(words) or 1),
                )
            )
        ranked.sort(key=lambda e: -e.relevance)
        return ranked[:k]
