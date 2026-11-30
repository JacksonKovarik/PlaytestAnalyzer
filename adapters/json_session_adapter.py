"""
JsonSessionAdapter — ADAPTER for JSON event logs

Accepts either a JSON array of event objects or an object with an "events"
array (the Minecraft playtest export in sample_data/ is the former).  Nested
objects are flattened with underscores, so {"stats": {"health": 20}} becomes
the field stats_health.  Key mapping:

    session_id | session              -> session_id
    event_id | turn | seq | step       -> seq
    action                             -> action
    event, outcome, game_version, instruction_id -> same-named fields
    player_type / source               -> ignored (the caller knows the source)
    everything else                    -> fields
"""

from __future__ import annotations

import json

from adapters.base import DatasetAdapter
from models.playtest_event import PlaytestEvent

_SESSION_KEYS = ("session_id", "session")
_SEQ_KEYS = ("event_id", "turn", "seq", "step")
_RESERVED = {"action", "event", "outcome", "game_version", "instruction_id",
             "player_type", "source", *_SESSION_KEYS, *_SEQ_KEYS}


def _flatten(obj: dict, prefix: str = "") -> dict:
    out = {}
    for key, val in obj.items():
        name = f"{prefix}_{key}" if prefix else key
        if isinstance(val, dict):
            out.update(_flatten(val, name))
        elif isinstance(val, list):
            out[name] = json.dumps(val)
        elif val is None:
            continue
        else:
            out[name] = val
    return out


class JsonSessionAdapter(DatasetAdapter):

    extensions = (".json",)

    def parse(self, data: bytes, *, source: str, filename: str = "") -> list[PlaytestEvent]:
        doc = json.loads(data.decode("utf-8-sig", errors="replace"))
        rows = doc.get("events", []) if isinstance(doc, dict) else doc
        if not isinstance(rows, list):
            raise ValueError(f"JsonSessionAdapter: {filename or 'file'} has no event list")

        events = []
        for i, row in enumerate(rows, start=1):
            if not isinstance(row, dict) or "action" not in row:
                raise ValueError(f"JsonSessionAdapter: event {i} in {filename or 'file'} has no 'action'")
            session = next((str(row[k]) for k in _SESSION_KEYS if row.get(k)), f"{source}_session")
            seq = next((row[k] for k in _SEQ_KEYS if isinstance(row.get(k), int)), i)
            events.append(PlaytestEvent(
                session_id=session,
                source=source,
                seq=seq,
                action=str(row["action"]),
                event=str(row.get("event") or ""),
                outcome=str(row.get("outcome") or ""),
                game_version=str(row.get("game_version") or ""),
                instruction_id=str(row.get("instruction_id") or ""),
                fields=_flatten({k: v for k, v in row.items() if k not in _RESERVED}),
            ))
        return events
