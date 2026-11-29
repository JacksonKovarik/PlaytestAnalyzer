"""
DatasetAdapter — ADAPTER (base class)

Turns the bytes of one uploaded log file into a list of PlaytestEvent rows.
Concrete adapters live in this package and register themselves just by
subclassing DatasetAdapter: ``adapters.adapter_for()`` discovers every module
in the package, so adding a format never edits an existing file.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from models.playtest_event import PlaytestEvent


class DatasetAdapter(ABC):

    #: lower-case file extensions this adapter claims, e.g. (".csv",)
    extensions: tuple[str, ...] = ()

    @classmethod
    def can_parse(cls, filename: str, data: bytes) -> bool:
        return filename.lower().endswith(cls.extensions)

    @abstractmethod
    def parse(self, data: bytes, *, source: str, filename: str = "") -> list[PlaytestEvent]:
        """Return the events in file order. ``source`` is 'human' or 'agent'."""


def coerce(value: str):
    """Turn a CSV cell into int/float when it looks numeric; keep text otherwise."""
    if value is None:
        return ""
    v = value.strip()
    if v == "":
        return ""
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v
