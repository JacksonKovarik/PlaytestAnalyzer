"""
SemanticIndex — vector half of the hybrid storage (ADR-002 revised)

TF-IDF vectors over each event's text rendering, cosine similarity for top-k
search.  Pure Python on purpose: it runs offline, needs no second API key and
no extra dependency.  The trade-off (no synonyms or paraphrase matching) is
recorded in ADR-002 and listed as a threat to validity.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from models.playtest_event import PlaytestEvent

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "of", "to", "in", "on", "is", "are", "for",
         "with", "by", "at", "as", "be", "it", "this", "that", "from", "any", "each",
         "session", "seq", "action", "event", "outcome", "ongoing", "human", "agent"}


def tokenize(text: str) -> list[str]:
    toks = []
    for tok in _TOKEN.findall(text.lower().replace("_", " ").replace("=", " ")):
        if tok in _STOP or tok.isdigit():
            continue
        toks.append(tok)
    return toks


class SemanticIndex:

    def __init__(self, events: list[PlaytestEvent]):
        self.events = events
        docs = [Counter(tokenize(ev.to_text())) for ev in events]
        n = len(docs) or 1
        df = Counter(t for d in docs for t in d)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}
        self.vectors = [self._weigh(d) for d in docs]

    def _weigh(self, counts: Counter) -> dict[str, float]:
        vec = {t: (1 + math.log(c)) * self.idf.get(t, 0.0) for t, c in counts.items()}
        norm = math.sqrt(sum(w * w for w in vec.values())) or 1.0
        return {t: w / norm for t, w in vec.items()}

    def search(self, query: str, k: int = 10, source: str | None = None,
               max_per_action: int | None = None) -> list[tuple[float, PlaytestEvent]]:
        """
        Top-k events by cosine similarity.  ``max_per_action`` caps how many
        hits may share one action, so k slots are not spent on near-identical
        rows (e.g. eleven copies of the same buy_wood turn).
        """
        q = self._weigh(Counter(tokenize(query)))
        scored = []
        for vec, ev in zip(self.vectors, self.events):
            if source and ev.source != source:
                continue
            score = sum(w * vec.get(t, 0.0) for t, w in q.items())
            if score > 0:
                scored.append((score, ev))
        scored.sort(key=lambda x: (-x[0], x[1].session_id, x[1].seq))
        if not max_per_action:
            return scored[:k]
        picked, per_action = [], {}
        for score, ev in scored:
            if per_action.get(ev.action, 0) < max_per_action:
                picked.append((score, ev))
                per_action[ev.action] = per_action.get(ev.action, 0) + 1
                if len(picked) == k:
                    break
        return picked
