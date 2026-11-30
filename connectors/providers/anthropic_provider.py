"""
AnthropicProvider — LLMProvider adapter for the Claude Messages API.

Streams the response (long inputs and reports can exceed HTTP timeouts
otherwise), uses adaptive thinking with the requested effort level, and opts
into server-side refusal fallbacks.  The SDK's automatic retries are off so a
single click is a single billed call, and ApiGuard applies the same daily cap
and cooldown as the OpenAI provider.
"""

from __future__ import annotations

import os
import time

from connectors.api_guard import ApiGuard
from connectors.providers.base import LLMProvider, LLMResponse, ProviderUnavailable


class AnthropicProvider(LLMProvider):

    name = "anthropic"
    requires_env = ("ANTHROPIC_API_KEY",)

    def __init__(self, model: str | None = None):
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise ProviderUnavailable("ANTHROPIC_API_KEY is not set (see .env.example)")
        try:
            import anthropic
        except ImportError as exc:  # pragma: no cover - depends on install
            raise ProviderUnavailable("pip install anthropic") from exc
        self.model = model or os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")
        self.client = anthropic.Anthropic(max_retries=0, timeout=600)
        self.guard = ApiGuard()

    def complete(self, *, system, user, effort, max_output_tokens) -> LLMResponse:
        self.guard.check_and_record(len(system) + len(user))
        start = time.perf_counter()
        with self.client.beta.messages.stream(
            model=self.model,
            # Thinking tokens count against max_tokens; leave room for the report.
            max_tokens=max(16000, max_output_tokens * 2),
            system=system,
            messages=[{"role": "user", "content": user}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            message = stream.get_final_message()
        latency = time.perf_counter() - start

        if message.stop_reason == "refusal":
            raise RuntimeError("The model declined this request (stop_reason=refusal).")
        text = "".join(b.text for b in message.content if b.type == "text")
        return LLMResponse(
            text=text,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
            latency_s=latency,
            model=message.model,
            truncated=message.stop_reason == "max_tokens",
        )
