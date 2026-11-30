"""
HybridRetrievalStrategy — SQL aggregates plus top-k retrieved raw events.

The aggregates give the LLM the deterministic picture; TF-IDF retrieval adds
the raw rows most related to the analysis brief, at most ``max_per_action``
rows per action so the slots cover different behaviours (the controlled-mode target
problem or the free-range priority hint and game parameters), so findings can
still cite concrete events.
"""

from __future__ import annotations

from retrieval.semantic_index import SemanticIndex
from strategies.base import ContextBundle, QueryStrategy
from strategies.sql_summary import render_summary


class HybridRetrievalStrategy(QueryStrategy):

    name = "hybrid"
    description = "SQL aggregates + top-k TF-IDF retrieved events per source."

    def __init__(self, k_per_source: int = 12, max_per_action: int | None = 3):
        # max_per_action was added after the first evaluation run showed 11 of
        # 12 retrieved agent rows were identical buy_wood turns (see
        # docs/architecture/CHANGES.md, change C9).
        self.k = k_per_source
        self.max_per_action = max_per_action

    def build(self, *, playtest_set, store, query) -> ContextBundle:
        index = SemanticIndex(store.events)
        lines, notes = [], []
        for src in store.sources():
            hits = index.search(query, k=self.k, source=src, max_per_action=self.max_per_action)
            notes.append(f"{src}: {len(hits)} events retrieved")
            lines.append(f"### Retrieved {src} events (most relevant to the brief first)")
            lines.extend(f"- {ev.to_text()}" for _, ev in hits)
            if not hits:
                lines.append("_(no event matched the brief)_")
        text = (
            "The datasets were parsed into a SQL store. Below are deterministic aggregates, "
            "then the raw events most relevant to the analysis brief. 'human' = Dataset A "
            "(human playtesters), 'agent' = Dataset B (agentic playtester). Only a subset "
            "of raw events is shown.\n\n"
            + render_summary(store)
            + "\n\n## Retrieved raw events\n\n"
            + "\n".join(lines)
        )
        return ContextBundle(self.name, text, notes)
