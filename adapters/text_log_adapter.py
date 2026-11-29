"""
TextLogAdapter — ADAPTER (fallback for .txt / .log)

Unstructured logs cannot be aggregated meaningfully, but they can still be
retrieved line by line.  Each non-empty line becomes one event whose action is
'log_line' and whose text is kept in fields['text'].
"""

from __future__ import annotations

from adapters.base import DatasetAdapter
from models.playtest_event import PlaytestEvent


class TextLogAdapter(DatasetAdapter):

    extensions = (".txt", ".log")

    def parse(self, data: bytes, *, source: str, filename: str = "") -> list[PlaytestEvent]:
        lines = data.decode("utf-8", errors="replace").splitlines()
        return [
            PlaytestEvent(session_id=f"{source}_log", source=source, seq=i,
                          action="log_line", fields={"text": line.strip()})
            for i, line in enumerate((ln for ln in lines if ln.strip()), start=1)
        ]
