"""
LLMProvider — PORT (ADR-006)

The one interface the rest of the system uses to call a language model.
Phase 2 to Phase 3 switched providers three times (Anthropic -> Gemini ->
OpenAI) and each switch rewrote LLMConnector; behind this port a provider is
one new file.  Providers register themselves by subclassing and setting
``name``; see ``connectors.providers.get_provider``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    latency_s: float
    model: str
    truncated: bool = False         # stopped on the output-token cap
    tokens_are_estimates: bool = False


class ProviderUnavailable(RuntimeError):
    """Raised when a provider's SDK or API key is missing."""


class LLMProvider(ABC):

    name: str = ""
    requires_env: tuple[str, ...] = ()

    @abstractmethod
    def complete(self, *, system: str, user: str, effort: str, max_output_tokens: int) -> LLMResponse:
        """Send one system + user prompt and return the text plus usage."""
