"""
CsvSessionAdapter — ADAPTER

Parses turn-based session logs exported as CSV (the format in
sample_data/human_sessions.csv).  Column names are matched loosely so other
exports with the same idea (session id, turn/step, action) also work:

    session_id | session          -> PlaytestEvent.session_id
    turn | step | seq | event_id  -> PlaytestEvent.seq
    action                        -> PlaytestEvent.action
    event, outcome, game_version, instruction_id -> same-named fields
    every other column            -> PlaytestEvent.fields (numbers coerced)
"""

from __future__ import annotations

import csv
import io

from adapters.base import DatasetAdapter, coerce
from models.playtest_event import PlaytestEvent

_SESSION_KEYS = ("session_id", "session")
_SEQ_KEYS = ("turn", "step", "seq", "event_id")
_RESERVED = {"action", "event", "outcome", "game_version", "instruction_id",
             *_SESSION_KEYS, *_SEQ_KEYS}


class CsvSessionAdapter(DatasetAdapter):

    extensions = (".csv",)

    def parse(self, data: bytes, *, source: str, filename: str = "") -> list[PlaytestEvent]:
        text = data.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or "action" not in [f.strip() for f in reader.fieldnames]:
            raise ValueError(f"CsvSessionAdapter: {filename or 'file'} has no 'action' column")

        events: list[PlaytestEvent] = []
        for i, raw in enumerate(reader, start=1):
            row = {(k or "").strip(): (v or "") for k, v in raw.items()}
            session = next((row[k] for k in _SESSION_KEYS if row.get(k)), f"{source}_session")
            seq_raw = next((row[k] for k in _SEQ_KEYS if row.get(k)), str(i))
            seq = coerce(seq_raw)
            events.append(PlaytestEvent(
                session_id=session.strip(),
                source=source,
                seq=seq if isinstance(seq, int) else i,
                action=row.get("action", "").strip(),
                event=row.get("event", "").strip(),
                outcome=row.get("outcome", "").strip(),
                game_version=row.get("game_version", "").strip(),
                instruction_id=row.get("instruction_id", "").strip(),
                fields={k: coerce(v) for k, v in row.items() if k and k not in _RESERVED},
            ))
        return events
