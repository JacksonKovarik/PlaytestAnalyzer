"""
RunMetrics — MODEL  (value object)

Recorded for every analysis run so cost, latency and context size can be shown
in the UI, written next to the CLI report (run.json) and aggregated by the
evaluation harness.  Phase 2 threw all of this away.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class RunMetrics:
    provider: str
    model: str
    strategy: str
    mode: str
    effort_level: str
    context_chars: int            # characters of dataset context sent to the LLM
    context_tokens_est: int       # chars / 4 estimate of the dataset context
    prompt_chars: int             # full system + user prompt characters
    input_tokens: int             # reported by the provider (estimated by the fake)
    output_tokens: int
    llm_latency_s: float          # wall clock around the provider call
    pipeline_latency_s: float     # ingest + store + retrieval, before the LLM call
    total_latency_s: float
    truncated: bool               # provider stopped on its output-token cap
    tokens_are_estimates: bool    # True for the fake provider
    human_events: int
    agent_events: int

    def to_dict(self) -> dict:
        return asdict(self)
