"""
PlaytestEvent — MODEL  (unified event schema)

Every dataset adapter turns a raw log file into a list of PlaytestEvent rows.
The rest of the pipeline (EventStore, SemanticIndex, QueryStrategy) only ever
sees this schema, so supporting a new log format means writing one adapter and
touching nothing else.

Core columns are the ones every game log has in some form; anything
game-specific (gold, wood, health, camera yaw, ...) goes into ``fields``.
Numeric values in ``fields`` are aggregated by EventStore; strings are kept as
categorical context.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PlaytestEvent:
    session_id: str
    source: str                 # 'human' | 'agent'
    seq: int                    # turn number or event index inside the session
    action: str
    event: str = ""             # free-text game event tag, e.g. 'traded_all_wood'
    outcome: str = ""           # 'ongoing' | 'victory' | 'defeat' | ...
    fields: dict = field(default_factory=dict)
    game_version: str = ""      # optional, for the instrumentation validity threat
    instruction_id: str = ""    # optional, agent instruction/prompt identifier

    def numeric_fields(self) -> dict[str, float]:
        return {
            k: float(v) for k, v in self.fields.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool)
        }

    def to_text(self) -> str:
        """One-line, human-readable rendering used for retrieval and prompts."""
        extras = " ".join(f"{k}={_fmt(v)}" for k, v in self.fields.items())
        parts = [
            f"[{self.source}] session={self.session_id} seq={self.seq}",
            f"action={self.action}",
            extras,
            f"event={self.event}" if self.event else "",
            f"outcome={self.outcome}" if self.outcome else "",
        ]
        return " ".join(p for p in parts if p)


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)
