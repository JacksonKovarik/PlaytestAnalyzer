# ADR-007: Fake provider and offline tests for testability and observability

- **Status:** Accepted
- **Date:** 2026-11-29

## Context
Phase 2's only test (`test_run.py`) called the live API and asserted nothing.
Graders have no API key, and LLM output is nondeterministic, so the system
could not be shown working or checked for regressions.

## Decision
- `FakeProvider`: deterministic, offline; returns a placeholder report that
  describes the context it received, with chars/4 token estimates flagged as
  estimates (`tokens_are_estimates=True`).
- An offline pytest suite: adapters, store aggregates, each strategy's context,
  `DataConnector` end to end in both modes × three strategies, CLI, API guard,
  a Streamlit `AppTest` smoke test, and an architecture test that fails if the
  core imports Streamlit or an LLM SDK.
- Observability: every run records `RunMetrics`; the UI shows them, the CLI
  writes `run.json`, the harness writes `runs.csv`.

## Consequences
- `pytest` runs in about a second with no network.
- Fake runs are valid for context size, token estimates and pipeline latency,
  **not** for accuracy or LLM latency; the harness refuses to compute recall
  for fake runs.
