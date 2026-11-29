# ADR-005: Retrieval as a Strategy, with full context kept as the measured baseline

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
Phase 2 always inlined both raw files in the prompt. Cost and latency grow with
log size, and the Phase 2 report was cut off by the output cap. We need to try
smaller contexts and measure whether they lose accuracy.

## Decision
A `QueryStrategy` interface decides what dataset context the LLM sees and
returns a `ContextBundle` (text + size):
- `FullContextStrategy` — the Phase 2 behaviour, kept unchanged as the baseline;
- `SqlSummaryStrategy` — deterministic SQL aggregates only;
- `HybridRetrievalStrategy` — aggregates + top-k TF-IDF events per source
  (capped per action, see CHANGES.md C9).

Strategies are discovered automatically; `get_strategy(name)` selects one.
Analysis mode (controlled / free-range) stays a prompt template and is
orthogonal to strategy.

## Consequences
- Cost of each strategy is measured per run (`RunMetrics`).
- Aggregates are larger than the raw file on tiny logs (1x fixture: +45%); they
  pay off from roughly 5x upward (see final evaluation, Q1/Q5).
- Non-structured logs (.txt/.log) only support the full and hybrid strategies
  meaningfully; aggregates over `log_line` events are trivial.
