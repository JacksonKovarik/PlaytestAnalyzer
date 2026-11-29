# Architecture changes from Phase 2

"Phase 2 (doc)" is the architecture described in the Phase 2 report;
"Phase 2 (code)" is what the repository actually contained (`master`,
`feature/gemini`, `feature/codex`). The evidence column says what in the
implementation or evaluation drove each change.

| # | Change | Phase 2 (doc) | Phase 2 (code) | Final | Evidence that drove it | Code |
|---|---|---|---|---|---|---|
| C1 | Dataset adapters + unified schema | Adapters for log formats | None: both files decoded and pasted into the prompt | `DatasetAdapter` with CSV, JSON and text adapters producing `PlaytestEvent` rows; auto-registered | Without parsed events nothing could be aggregated or retrieved; the Minecraft logs (JSON) arrived during Phase 3 and needed a second format | `adapters/`, `models/playtest_event.py` |
| C2 | Hybrid storage (ADR-002 revised) | SQL + neural vector embeddings | None | In-memory SQLite `EventStore` + pure-Python TF-IDF `SemanticIndex` | Embeddings need a second API key and network, which breaks the offline grading requirement; scoped down honestly | `storage/`, `retrieval/`, [ADR-002](adr/ADR-002-hybrid-storage-revised.md) |
| C3 | Retrieval as a Strategy (ADR-005) | Strategy classes | `if/else` on mode inside `LLMConnector`; raw files always inlined | `QueryStrategy` with Full (Phase 2 baseline), SQL summary, Hybrid | Needed a measurable baseline to answer Q1 and Q5; mode and retrieval had been tangled together | `strategies/`, [ADR-005](adr/ADR-005-retrieval-strategy.md) |
| C4 | LLM provider port (ADR-006) | Single provider assumed | Three providers across branches (Anthropic → Gemini → OpenAI), each switch rewrote `LLMConnector` | `LLMProvider` port; OpenAI, Anthropic, Fake adapters | Git history: the Gemini → OpenAI switch modified 6 files and the `LLMConnector` class (measured in `eval/extensibility.py`) | `connectors/providers/`, [ADR-006](adr/ADR-006-llm-provider-port.md) |
| C5 | Fake provider + offline tests (ADR-007) | Not addressed | `test_run.py` always called the live API and asserted nothing | `FakeProvider`, 43 pytest tests, architecture import check, Streamlit `AppTest` smoke test, all offline | The instructor asked to "show this is all working" and graders have no key | `connectors/providers/fake_provider.py`, `tests/`, [ADR-007](adr/ADR-007-fake-provider-offline-tests.md) |
| C6 | Model layer decoupled from UI | MVC separation claimed | `PlaytestSet` imported Streamlit's `UploadedFile` | `PlaytestSet` holds bytes + filename; `from_filelike` converts at the controller boundary | Layer check would have failed; CLI and harness cannot create Streamlit objects | `models/playtest_set.py` |
| C7 | Run metrics | Not addressed | Token counts and latency discarded; saved report cut off mid-sentence (608 chars) | `RunMetrics` on every run: tokens, latency (pipeline and LLM), context size, truncation flag; shown in UI and `run.json` | Truncated Phase 2 report (`eval/reference_reports/phase2_openai_strategy_freerange_medium.md`) went unnoticed because nothing recorded it | `models/run_metrics.py`, `views/results_screen.py` |
| C8 | Cost safeguards generalised | — | `ApiGuard` (daily cap, cooldown, input cap) existed only for OpenAI, uncommitted | Applied to every paid provider; `API_*` env names, old `OPENAI_*` still read | Provider port made the guard provider-specific code otherwise | `connectors/api_guard.py` |
| C9 | Diversified hybrid retrieval | — | — | `max_per_action=3` cap on retrieved rows per action | First evaluation run: 11 of 12 retrieved agent rows were identical `buy_wood` turns; evidence coverage was 0.50 in all four base cells. After the cap: 0.75 / 0.50 / 0.50 / 0.75 (mean 0.50 → 0.625) at the same token cost | `retrieval/semantic_index.py`, `strategies/hybrid_retrieval.py` |
| C10 | One pipeline, three entry points | UI only | UI plus ad-hoc scripts (`test_run.py`, `run_minecraft.py`) that bypassed nothing but measured nothing | CLI (`python -m playtestanalyzer`) and eval harness call the same `DataConnector` as the UI | Reproducibility requirement for the final implementation | `playtestanalyzer/`, `eval/` |
| C11 | SQL summary trimmed | — | — | Per-session outcome table removed (win-rate table kept) | First build: the per-session table grew with session count, against the purpose of aggregation | `strategies/sql_summary.py` |

## What did not change

- **Centralized Controller** (Phase 2 ADR): every screen transition still goes
  through `ScreenController`; it now also passes strategy and provider.
- **Two analysis modes** (controlled, free-range) and their prompt templates.
- **MVC split** of the Streamlit app and the five screens.

## Changes considered and not made

| Option | Why not |
|---|---|
| Neural embeddings for the vector index | Needs a second API key and network; breaks offline grading. Future work (ADR-002). |
| Persisting the SQLite store across runs (session history) | Not needed to answer any GQM question; remains in README future work. |
| Making hybrid send all rows matching the brief | Would re-grow with log size and defeat Q5; top-k with a per-action cap kept the size flat. |
