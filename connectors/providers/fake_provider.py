"""
FakeProvider — offline, deterministic LLMProvider (ADR-007)

Lets graders and the test suite run the whole pipeline with no API key and no
network.  It does not analyse anything: the report it returns describes the
context it received, and token counts are chars/4 estimates.  Accuracy numbers
must never be computed from fake runs.
"""

from __future__ import annotations

import re
import time

from connectors.providers.base import LLMProvider, LLMResponse


class FakeProvider(LLMProvider):

    name = "fake"
    MODEL = "fake-deterministic-v1"

    def complete(self, *, system, user, effort, max_output_tokens) -> LLMResponse:
        start = time.perf_counter()
        mode = "CONTROLLED" if "Analysis Mode: CONTROLLED" in user else "FREE-RANGE"
        tables = len(re.findall(r"^\|---", user, flags=re.M))
        retrieved = len(re.findall(r"^- \[(human|agent)\]", user, flags=re.M))
        raw = "<human_dataset>" in user
        text = (
            "# Offline report (fake provider)\n\n"
            "> This report was produced by the **fake** provider so the pipeline can run "
            "without an API key. It does not contain real analysis. Re-run with "
            "`--provider openai` or `--provider anthropic` for findings.\n\n"
            "## What the Comparison Engine received\n\n"
            f"- Analysis mode: **{mode}**, effort: **{effort}**\n"
            f"- System prompt: {len(system):,} characters\n"
            f"- User message: {len(user):,} characters (~{len(user) // 4:,} tokens)\n"
            f"- Raw datasets inlined: {'yes' if raw else 'no'}\n"
            f"- SQL aggregate tables: {tables}\n"
            f"- Retrieved raw events: {retrieved}\n"
        )
        return LLMResponse(
            text=text,
            input_tokens=(len(system) + len(user)) // 4,
            output_tokens=len(text) // 4,
            latency_s=time.perf_counter() - start,
            model=self.MODEL,
            tokens_are_estimates=True,
        )
