# PlaytestAnalyzer

PlaytestAnalyzer compares **human playtest logs** with **AI-agent playtest logs**
of the same game and asks an LLM, acting as a neutral Comparison Engine, for a
report of exploits the agent found, behavioural differences, and data anomalies
that look like bugs. Phase 3 also makes the tool the object of study: it
measures how the choice of LLM context (raw files, SQL aggregates, or a hybrid
of aggregates and retrieved rows) affects cost, latency, accuracy and
extensibility.

Everything below runs **offline with no API key** (a deterministic fake LLM
provider stands in). Set an OpenAI, Anthropic or Gemini key to get real reports.

## Quick start (about one minute)

```bash
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                                          # 47 offline tests
python -m playtestanalyzer analyze --preset strategy --strategy hybrid
```

The last command writes `out/report.md`, `out/context.md` (exactly what the LLM
would see) and `out/run.json` (tokens, latency, context size). Then:

```bash
streamlit run app.py                     # web UI at http://localhost:8501
python -m eval.run_eval                  # full evaluation, offline (~5 s)
bash scripts/demo.sh                     # the scripted class demo, offline
```

`make install test demo eval app` does the same if you have `make`.
Requires Python 3.10 or newer (developed on 3.11 and 3.13).

## Getting real reports

```bash
cp .env.example .env      # then set OPENAI_API_KEY, ANTHROPIC_API_KEY or GEMINI_API_KEY
python -m playtestanalyzer analyze --preset minecraft --strategy hybrid --provider anthropic
python -m eval.run_eval --provider openai --repeats 5          # prints a cost estimate, then stops
python -m eval.run_eval --provider openai --repeats 5 --yes    # runs the ~48-call sweep
python -m playtestanalyzer analyze --preset strategy --strategy hybrid --provider gemini
python -m eval.run_eval --provider gemini --repeats 5 --yes
```

With a key set, the UI and CLI pick that provider automatically (if several keys
are set, the first alphabetically wins; set `PLAYTEST_PROVIDER` to choose).
Gemini uses `GEMINI_MODEL` (default `gemini-3.8-flash`) and needs `google-genai`. Paid calls go
through `ApiGuard`: at most `API_MAX_CALLS_PER_DAY` calls (default 20), a
cooldown between calls, and an input-size cap (see `.env.example`). The harness
raises the cap for the sweep only after `--yes`.

## What it does

| Mode | When to use |
|---|---|
| **Controlled** | You have a hypothesis: give a target problem and success criteria; the report confirms or rules it out |
| **Free-Range** | No hypothesis yet: give the game rules; the report surfaces anything interesting |

| Retrieval strategy | What the LLM sees |
|---|---|
| `full` | Both raw files inlined (the Phase 2 design, kept as the baseline) |
| `sql` | Deterministic SQL aggregates: win rates, action mix, action transitions, per-action resource deltas, value ranges, impossible values |
| `hybrid` | The SQL aggregates plus the raw events most relevant to the brief (TF-IDF, top 12 per source, at most 3 per action) |

Accepted files: `.csv` (turn/session logs), `.json` (event arrays, nested
fields flattened), `.txt` / `.log` (one event per line). Adding a format is one
new file in `adapters/`.

## CLI

```bash
python -m playtestanalyzer analyze --preset {strategy,minecraft} \
    [--mode controlled|freerange] [--strategy full|sql|hybrid] \
    [--provider fake|openai|anthropic|gemini] [--effort low|medium|high] [--out-dir out]

python -m playtestanalyzer analyze --human my_humans.csv --agent my_agent.csv \
    --game "My Game" --mode freerange --game-params "Rules of the game ..."

python -m playtestanalyzer compare --preset minecraft     # context size per strategy
```

## Repository layout

```
app.py                    Streamlit entry point
playtestanalyzer/         CLI (python -m playtestanalyzer) and sample-data presets
controllers/              ScreenController (UI routing), DataConnector (pipeline orchestrator)
views/                    Five Streamlit screens + shared run options
models/                   PlaytestSet, PlaytestGoal, UserBounds, PlaytestEvent, RunMetrics
adapters/                 DatasetAdapter: CSV, JSON, text log (auto-discovered)
storage/                  EventStore: in-memory SQLite with aggregate queries
retrieval/                SemanticIndex: TF-IDF top-k search
strategies/               QueryStrategy: full, sql, hybrid (auto-discovered)
connectors/               LLMConnector (prompts), ApiGuard, providers/ (OpenAI, Anthropic, Gemini, Fake)
tests/                    Offline pytest suite, incl. layer-boundary and Streamlit smoke tests
eval/                     Harness, ground truth, fixture generator, reference reports, results/final
sample_data/              Turn-based strategy CSVs and Minecraft JSON logs (human + agent)
docs/architecture/        Final architecture package: C4, class, sequence diagrams, ADRs, changes
docs/evaluation/          Final GQM evaluation
docs/DEMO.md              Demo script with offline fallback
```

## Reproducing the evaluation

`python -m eval.run_eval` regenerates the seeded 5x/20x fixtures if needed,
runs datasets × {full, sql, hybrid} × {controlled, freerange} × repeats plus
the scaling sweep, scores real reports against `eval/ground_truth.yaml`,
measures extensibility from git (`[ext:*]` commits) and runs the test suite.
It writes `eval/results/<timestamp>-<provider>/` with `summary.md`, `runs.csv`,
`meta.json`, one report per run and PNG charts. The recorded run used in the
final evaluation is `eval/results/final/`.

## Future work

- Real-provider sweep (the harness is ready; it needs a key and a few dollars)
- Neural embeddings behind `SemanticIndex` (ADR-002)
- Session history: persist `EventStore` runs to compare builds
- Diff mode: compare two reports from different game versions
- Multi-file datasets per side, merged before analysis
