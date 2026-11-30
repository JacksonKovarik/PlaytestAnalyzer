"""
OpenAIProvider — LLMProvider adapter for the OpenAI Responses API.

Carries over the Phase 2/feature-codex behaviour: reasoning effort per level,
no automatic SDK retries (each retry can be billed) and the ApiGuard daily
cap / cooldown / input-size checks.
"""

from __future__ import annotations

import os
import time

from connectors.api_guard import ApiGuard
from connectors.providers.base import LLMProvider, LLMResponse, ProviderUnavailable


class OpenAIProvider(LLMProvider):

    name = "openai"
    requires_env = ("OPENAI_API_KEY",)

    def __init__(self, model: str | None = None):
        if not os.environ.get("OPENAI_API_KEY"):
            raise ProviderUnavailable("OPENAI_API_KEY is not set (see .env.example)")
        try:
            from openai import OpenAI
        except ImportError as exc:  # pragma: no cover - depends on install
            raise ProviderUnavailable("pip install openai") from exc
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-5-codex")
        self.client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], max_retries=0, timeout=300)
        self.guard = ApiGuard()

    def complete(self, *, system, user, effort, max_output_tokens) -> LLMResponse:
        self.guard.check_and_record(len(system) + len(user))
        start = time.perf_counter()
        resp = self.client.responses.create(
            model=self.model,
            instructions=system,
            input=user,
            max_output_tokens=max_output_tokens,
            reasoning={"effort": effort},
        )
        latency = time.perf_counter() - start
        details = getattr(resp, "incomplete_details", None)
        truncated = getattr(resp, "status", "") == "incomplete" and \
            getattr(details, "reason", "") == "max_output_tokens"
        usage = getattr(resp, "usage", None)
        return LLMResponse(
            text=resp.output_text,
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,
            latency_s=latency,
            model=self.model,
            truncated=truncated,
        )
