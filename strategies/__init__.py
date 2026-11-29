"""
Retrieval strategies.  ``get_strategy(name)`` finds the QueryStrategy subclass
with that ``name`` among every module in this package (auto-discovered).
"""

from __future__ import annotations

import importlib
import pkgutil

from strategies.base import ContextBundle, QueryStrategy  # noqa: F401


def _load_all() -> None:
    for info in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{info.name}")


def available_strategies() -> dict[str, type[QueryStrategy]]:
    _load_all()
    return {c.name: c for c in QueryStrategy.__subclasses__() if c.name}


def get_strategy(name: str, **kw) -> QueryStrategy:
    strategies = available_strategies()
    if name not in strategies:
        raise ValueError(f"Unknown strategy '{name}'. Choose one of: {', '.join(sorted(strategies))}")
    return strategies[name](**kw)
