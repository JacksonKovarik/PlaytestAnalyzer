# AI usage log

## 2026-11-29 — Phase 3 implementation, evaluation and architecture package

- **Tool:** Claude (Claude Code), working in a project thread for Jackson.
- **Asked for:** close the implementation gaps for the final deliverables
  (final implementation with reproducible scripts, architecture package with
  changes from Phase 2, final GQM evaluation, runnable demo), following the
  Phase 3 plan.
- **What the AI produced:** the adapter / store / strategy / provider pipeline,
  CLI, UI run options and metrics panel, offline test suite, evaluation harness,
  ground-truth file, fixture generator, architecture diagrams and ADRs, the
  final evaluation write-up and the demo script.
- **What came from the team:** the Phase 2 code and branches, the Phase 3 plan,
  the sample datasets, the uncommitted `ApiGuard` (from Jackson's local
  checkout), and the two real Phase 2 LLM reports in `eval/reference_reports/`.
- **How it was checked:** every ground-truth defect was verified against the
  data with a script; the test suite, CLI, demo script and Streamlit smoke test
  were run; the evaluation numbers come from `eval/results/final/`.
- **Not verified:** no real-provider sweep was run (no API key was available);
  the Anthropic provider was not exercised against the live API.
- **Team review needed:** read the final evaluation's conclusions before
  quoting them in the report or slides.
