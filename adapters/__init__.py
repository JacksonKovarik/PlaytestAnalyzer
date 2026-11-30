"""
Dataset adapters.

``adapter_for(filename, data)`` returns an instance of the first registered
adapter that claims the file.  Registration is automatic: every module in this
package is imported once and every DatasetAdapter subclass is a candidate.
"""

from __future__ import annotations

import importlib
import pkgutil

from adapters.base import DatasetAdapter

_loaded = False


def _load_all() -> None:
    global _loaded
    if _loaded:
        return
    for info in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{info.name}")
    _loaded = True


def _all_subclasses(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from _all_subclasses(sub)


def registered_adapters() -> list[type[DatasetAdapter]]:
    _load_all()
    return [c for c in _all_subclasses(DatasetAdapter) if c.extensions]


def adapter_for(filename: str, data: bytes) -> DatasetAdapter | None:
    for cls in registered_adapters():
        if cls.can_parse(filename, data):
            return cls()
    return None
