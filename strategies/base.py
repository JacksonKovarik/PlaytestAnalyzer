"""
QueryStrategy — STRATEGY (base class, ADR-005)

Decides what dataset context the LLM sees.  Every strategy returns a
ContextBundle with the text plus its size, so the cost of a strategy is
measured, not guessed.  Strategies register themselves by subclassing and
setting ``name``; see ``strategies.get_strategy``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from models.playtest_set import PlaytestSet
from storage.event_store import EventStore


@dataclass
class ContextBundle:
    strategy: str
    text: str
    notes: list[str] = field(default_factory=list)

    @property
    def chars(self) -> int:
        return len(self.text)

    @property
    def tokens_est(self) -> int:
        return estimate_tokens(self.text)


def estimate_tokens(text: str) -> int:
    """~4 characters per token; used only where no provider count exists."""
    return (len(text) + 3) // 4


class QueryStrategy(ABC):

    name: str = ""
    description: str = ""
    needs_events: bool = True

    @abstractmethod
    def build(self, *, playtest_set: PlaytestSet, store: EventStore, query: str) -> ContextBundle:
        """Return the dataset context for one analysis."""


# ── Markdown helpers shared by strategies ─────────────────────────────────────

def md_table(rows: list[dict], columns: list[str] | None = None) -> str:
    if not rows:
        return "_(none)_"
    cols = columns or list(rows[0].keys())
    head = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join("---" for _ in cols) + "|"
    body = ["| " + " | ".join(_cell(r.get(c)) for c in cols) + " |" for r in rows]
    return "\n".join([head, sep, *body])


def _cell(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v).replace("|", "/")
