"""
LLM provider adapters behind the LLMProvider port.

``get_provider(name)`` returns an instance of the provider whose ``name``
matches; every module in this package is discovered automatically, so a new
provider never edits an existing file.  ``default_provider_name()`` picks a
real provider when its key is set and falls back to the offline fake.
"""

from __future__ import annotations

import importlib
import os
import pkgutil

from connectors.providers.base import LLMProvider, LLMResponse, ProviderUnavailable  # noqa: F401


def _load_all() -> None:
    for info in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{info.name}")


def available_providers() -> dict[str, type[LLMProvider]]:
    _load_all()
    return {c.name: c for c in LLMProvider.__subclasses__() if c.name}


def get_provider(name: str, **kw) -> LLMProvider:
    providers = available_providers()
    if name not in providers:
        raise ValueError(f"Unknown provider '{name}'. Choose one of: {', '.join(sorted(providers))}")
    return providers[name](**kw)


def default_provider_name() -> str:
    """First real provider whose environment is configured, else 'fake'."""
    explicit = os.environ.get("PLAYTEST_PROVIDER")
    if explicit:
        return explicit
    for name, cls in sorted(available_providers().items()):
        if name != "fake" and cls.requires_env and all(os.environ.get(v) for v in cls.requires_env):
            return name
    return "fake"
