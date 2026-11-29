"""
SqlSummaryStrategy — deterministic aggregates only.

Renders EventStore aggregates (overview, win rates, action mix, transitions,
per-action deltas, value ranges, impossible values, categorical values) as
Markdown tables.  Size grows with the number of distinct actions and fields,
not with the number of rows.
"""

from __future__ import annotations

import re

from strategies.base import ContextBundle, QueryStrategy, md_table

# Coordinates and orientation change on every event; their per-action deltas
# are noise for an analyst, so they are reported as ranges only.
_COORDINATE_LIKE = re.compile(r"(^|_)(x|y|z|yaw|pitch|position|camera|timestamp|time|sec)($|_)")


def render_summary(store) -> str:
    keys = [k for k in store.numeric_keys() if not _COORDINATE_LIKE.search(k)]
    parts = [
        "## Dataset overview",
        md_table(store.source_overview()),
        "## Session outcomes and win rate",
        md_table(store.win_rates()),
        "## Action mix (count and % of that source's events)",
        md_table(store.action_frequency()),
        "## Most common consecutive action pairs",
        md_table(store.action_transitions()),
        "## Effect of each action on numeric fields (value minus previous value, same session)",
        md_table(store.action_deltas(keys)),
        "## Numeric field ranges",
        md_table(store.numeric_ranges()),
        "## Negative (impossible) values",
        md_table(store.impossible_values()),
        "## Game event tags",
        md_table(store.event_tags()),
        "## Categorical field values",
        md_table(store.categorical_values()),
    ]
    return "\n\n".join(parts)


class SqlSummaryStrategy(QueryStrategy):

    name = "sql"
    description = "SQL aggregates only (no raw rows)."

    def build(self, *, playtest_set, store, query) -> ContextBundle:
        text = (
            "The datasets were parsed into a SQL store. Below are deterministic aggregates; "
            "'human' rows are Dataset A (human playtesters) and 'agent' rows are Dataset B "
            "(agentic playtester). Raw rows are not included.\n\n"
            + render_summary(store)
        )
        return ContextBundle(self.name, text)
