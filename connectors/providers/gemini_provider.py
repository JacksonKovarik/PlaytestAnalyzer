"""
GeminiProvider — LLMProvider adapter for the Google Gemini API (google-genai SDK).

Carries over the Phase 2/feature-gemini behaviour: one attempt per call (no
automatic SDK retries, since each retry can be billed), a 300 s timeout and a
capped thinking budget.  Gemini's hidden thinking tokens count against
max_output_tokens, so the budget is added on top of the report's cap; the
Phase 2 branch saw a 4096 cap cut the medium report off after one bullet.
ApiGuard applies the same daily cap and cooldown as the other paid providers.
"""

from __future__ import annotations

import os
import time

from connectors.api_guard import ApiGuard
from connectors.providers.base import LLMProvider, LLMResponse, ProviderUnavailable

# Thinking tokens allowed per effort level.
THINKING_BUDGET = {"low": 1024, "medium": 2048, "high": 4096}

# Finish reasons that mean the model returned no usable report.
_BLOCKED = {"SAFETY", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT", "SPII"}


class GeminiProvider(LLMProvider):

    name = "gemini"
    requires_env = ("GEMINI_API_KEY",)

    def __init__(self, model: str | None = None):
        if not os.environ.get("GEMINI_API_KEY"):
            raise ProviderUnavailable("GEMINI_API_KEY is not set (see .env.example)")
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:  # pragma: no cover - depends on install
            raise ProviderUnavailable("pip install google-genai") from exc
        self._types = types
        self.model = model or os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
        self.client = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(
                timeout=300_000,  # milliseconds
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        self.guard = ApiGuard()

    def complete(self, *, system, user, effort, max_output_tokens) -> LLMResponse:
        self.guard.check_and_record(len(system) + len(user))
        types = self._types
        budget = THINKING_BUDGET.get(effort, THINKING_BUDGET["medium"])
        start = time.perf_counter()
        resp = self.client.models.generate_content(
            model=self.model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=max_output_tokens + budget,
                thinking_config=types.ThinkingConfig(thinking_budget=budget),
            ),
        )
        latency = time.perf_counter() - start

        candidate = (resp.candidates or [None])[0]
        reason = getattr(getattr(candidate, "finish_reason", None), "name", "") or ""
        if reason in _BLOCKED:
            raise RuntimeError(f"Gemini declined this request (finish_reason={reason}).")
        feedback = getattr(resp, "prompt_feedback", None)
        if candidate is None and getattr(feedback, "block_reason", None):
            raise RuntimeError(f"Gemini blocked the prompt ({feedback.block_reason}).")

        usage = getattr(resp, "usage_metadata", None)
        output = (getattr(usage, "candidates_token_count", 0) or 0) + \
                 (getattr(usage, "thoughts_token_count", 0) or 0)  # thoughts are billed as output
        return LLMResponse(
            text=resp.text or "",
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=output,
            latency_s=latency,
            model=self.model,
            truncated=reason == "MAX_TOKENS",
        )
