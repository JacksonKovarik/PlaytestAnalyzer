"""
FullContextStrategy — the Phase 2 design, kept as the measured baseline.

Both raw files are decoded and inlined verbatim, exactly as Phase 2's
LLMConnector did.  Cost grows linearly with log size.
"""

from __future__ import annotations

from strategies.base import ContextBundle, QueryStrategy


class FullContextStrategy(QueryStrategy):

    name = "full"
    description = "Baseline (Phase 2): both raw files inlined verbatim."
    needs_events = False

    def build(self, *, playtest_set, store, query) -> ContextBundle:
        c = playtest_set.extract_contents()
        text = (
            "--- DATASET A: HUMAN PLAYTEST DATA ---\n"
            "<human_dataset>\n"
            f"{c['human_content']}\n"
            "</human_dataset>\n\n"
            "--- DATASET B: AGENTIC PLAYTEST DATA ---\n"
            "<agent_dataset>\n"
            f"{c['agent_content']}\n"
            "</agent_dataset>"
        )
        return ContextBundle(self.name, text)
