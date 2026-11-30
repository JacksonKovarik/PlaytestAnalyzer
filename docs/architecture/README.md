# Final architecture package

## 1. System context

![C4 context](diagrams/c4_context.png)

PlaytestAnalyzer compares a human playtest log with an AI-agent playtest log of
the same game and returns a report of exploits, behavioural differences and
likely bugs. Phase 3 adds a second kind of user, the grader or developer, who
must be able to run everything offline, with no API key.

## 2. Containers

![C4 containers](diagrams/c4_container.png)

Three entry points (Streamlit UI, CLI, evaluation harness) call the **same**
`DataConnector.run_analysis()`, so the numbers the harness measures are the
numbers the UI produces. The SQLite store is in memory and lives for one run.

## 3. Components (final)

![Final components](diagrams/component_final.png)

The pipeline is **adapter → store → strategy → LLM port**, orchestrated by
`DataConnector`:

| Component | Pattern | Code |
|---|---|---|
| `DatasetAdapter` + `CsvSessionAdapter`, `JsonSessionAdapter`, `TextLogAdapter` | Adapter, auto-registered | `adapters/` |
| `PlaytestEvent` | Unified event schema | `models/playtest_event.py` |
| `EventStore` | Repository over in-memory SQLite | `storage/event_store.py` |
| `SemanticIndex` | TF-IDF vector index (hybrid storage half) | `retrieval/semantic_index.py` |
| `QueryStrategy` + `FullContextStrategy`, `SqlSummaryStrategy`, `HybridRetrievalStrategy` | Strategy | `strategies/` |
| `LLMConnector` | Prompt templates (controlled / free-range) | `connectors/llm_connector.py` |
| `LLMProvider` + `OpenAIProvider`, `AnthropicProvider`, `FakeProvider` | Port and adapters | `connectors/providers/` |
| `ApiGuard` | Rate/cost guard for paid providers | `connectors/api_guard.py` |
| `RunMetrics` | Value object | `models/run_metrics.py` |
| `ScreenController` + views | Centralized Controller (unchanged from Phase 2) | `controllers/`, `views/` |

Analysis mode (controlled vs free-range) and retrieval strategy are orthogonal:
any mode runs with any strategy, which gives the evaluation its 3 × 2 matrix.

Layer rules, enforced by `tests/test_architecture.py`:

- models, adapters, storage, retrieval, strategies, `DataConnector`,
  `LLMConnector` and the provider port import neither Streamlit nor any LLM SDK;
- views never import an LLM SDK;
- only files in `connectors/providers/` import `openai` or `anthropic`;
- adapter, strategy and provider packages discover their classes automatically
  (`pkgutil`), so adding one never edits an existing file.

## 4. Phase 2 as built, for comparison

![Phase 2 components](diagrams/component_phase2.png)

The two shaded classes are where Phase 2 broke its own architecture:
`PlaytestSet` imported Streamlit, and `LLMConnector` mixed prompt building,
mode branching and a hard-coded SDK call, so every provider switch rewrote it.
The Phase 2 report also described adapters, hybrid SQL + vector storage and
strategy classes, none of which were in the code. See [CHANGES.md](CHANGES.md).

## 5. Classes

![Class diagram](diagrams/classes.png)

## 6. One analysis run

![Sequence](diagrams/sequence.png)
