# Final evaluation

All numbers come from `eval/results/final/` (`summary.md`, `runs.csv`,
`meta.json`), produced by `python -m eval.run_eval --out eval/results/final`,
plus the two real LLM reports kept from Phase 2 in `eval/reference_reports/`.
Anyone can regenerate the offline numbers in about five seconds.

**Read this first.** No API key was available when this evaluation was run, so
the sweep used the offline **fake** provider. That makes the *context-size*
results (tokens sent, cost estimates, scaling, pipeline latency) real
measurements, and makes the *LLM* results (report accuracy and LLM latency per
strategy) **not yet measured**. Section 6 lists exactly what a real sweep would
add, and the harness that runs it is ready (`--provider openai|anthropic`).

## 1. GQM recap

**Goal.** Analyse the PlaytestAnalyzer architecture (adapter-based ingestion,
strategy-based context retrieval and a provider-agnostic LLM port) for the
purpose of evaluation with respect to LLM cost, response latency, analysis
accuracy and extensibility, from the viewpoint of software architects and QA
tool developers, in the context of comparing paired human and agentic playtest
logs.

| Question | Metrics | Status |
|---|---|---|
| Q1 Does targeted retrieval cut cost and latency vs full context? | input/output tokens, latency median and p95, est. cost per query | Tokens and cost: measured (estimated tokens). LLM latency: not measured |
| Q2 Does the smaller context keep accuracy? | recall of seeded defects, false positives, truncation rate | Baseline: 2 real reports. Per strategy: offline evidence-coverage proxy only |
| Q3 How cheaply can the system be extended? | files changed, lines added, existing classes modified | Measured from git |
| Q4 Is the core testable without the UI or a live LLM? | offline tests passing, layer violations, suite time | Measured |
| Q5 How do cost and latency grow with log size? | input tokens and latency per strategy at 1x, 5x, 20x | Tokens: measured. LLM latency: not measured |

## 2. Method

- **Testbed.** Two paired datasets in `sample_data/`: a turn-based strategy
  game (CSV, 5 human and 5 agent sessions, 68 and 58 turns) and Minecraft
  survival (JSON, 100 human and 100 agent events). Scaling fixtures (5x, 20x)
  are seeded copies of the strategy CSVs (`eval/generate_fixtures.py`) that
  keep every per-action delta, so the seeded defects survive scaling.
- **Run matrix.** 2 datasets × 3 strategies × 2 modes × 3 repeats = 36 runs,
  plus 2 sizes × 3 strategies × 3 repeats = 18 scaling runs (54 total, 0
  failed). The fake provider is deterministic, so repeats only confirm that.
- **Ground truth.** `eval/ground_truth.yaml`: 5 defects in the strategy data
  and 6 in the Minecraft data, each verified against the files with a script
  (not taken from an LLM report), each with match patterns and demonstrating
  rows.
- **Accuracy scoring.** Keyword recall against the ground truth for real
  reports, plus a manual check. Offline proxy: *evidence coverage*, the share
  of row-backed defects for which the strategy's context still contains at
  least one demonstrating row.
- **Tokens.** Fake runs estimate tokens as characters / 4 of the exact prompt
  a real provider would receive. Cost = tokens × list price in
  `eval/prices.yaml` (Claude Opus 5.5 $4 / 1M input; GPT-5-codex $1.25 / 1M
  input).

## 3. Results by question

### Q1. Does targeted retrieval cut LLM cost and latency?

**Observed results** (free-range; controlled differs by < 2%):

| Dataset | Strategy | Context chars | Input tokens (est.) | vs full | Est. input cost, Opus 5.5 |
|---|---|---|---|---|---|
| Minecraft (200 events) | full | 113,244 | 28,938 | 100% | $0.116 |
| | sql | 9,012 | 2,880 | 10% | $0.012 |
| | hybrid | 17,508 | 5,004 | 17% | $0.020 |
| Strategy CSV (126 turns) | full | 6,940 | 2,336 | 100% | $0.009 |
| | sql | 11,143 | 3,386 | 145% | $0.014 |
| | hybrid | 15,423 | 4,456 | 191% | $0.018 |

Pipeline overhead (parse, SQLite, retrieval) before the LLM call: 3–19 ms at
base size. LLM latency per strategy: **not measured** (fake provider).

**Interpretation.** Targeted context cuts input tokens by 83–90% when the log
is verbose (Minecraft JSON, many fields per event). On the small, terse CSV the
aggregates are *larger* than the raw file: the fixed cost of the summary tables
(about 11k characters) outweighs 7k characters of data. Retrieval is a win
only above a size threshold, which Q5 locates.

**Limitations and threats.** Token counts are a chars/4 estimate, not a
tokenizer count; real counts typically differ by 10–30% but by the same factor
for every strategy, so the ratios hold better than the absolute numbers. Output
tokens, which cost 5–8× more per token than input, are not measured and may
differ by strategy. Prices change; they are read from one file.

**Supported conclusions.**
- For logs the size of the Minecraft sample or larger, the SQL and hybrid
  strategies send 10–17% of the baseline's input tokens.
- For very small logs, full context is the cheapest strategy.
- The added pipeline latency is in milliseconds.

**Not yet supported.**
- That hybrid or SQL reduce *end-to-end latency* or *total cost* (output tokens
  and LLM latency need a real sweep).

### Q2. Does the smaller context keep analysis accuracy?

**Observed results.**

*Real full-context reports from Phase 2 (baseline, n = 1 each):*

| Report | Keyword recall | Manual check | Notes |
|---|---|---|---|
| OpenAI (gpt-5-codex), strategy CSV, free-range, medium | 3 / 5 | 3 clear, 1 partial (trade loop only implied), 1 missed | **Truncated** at 608 characters, mid-sentence: truncation rate 1 / 1 |
| Gemini, Minecraft, free-range, medium | 6 / 6 | 6 / 6 agree | 1 false positive (fall damage from 1–3 block drops, which do no damage in vanilla), 1 unverifiable claim (crafting without a placed table), 1 wrong evidence item (6.44 blocks/s cited as over a 7.1 cap) |

Keyword and manual judgments agreed on 10 of 11 defects (91%).

*Offline evidence coverage per strategy (share of row-backed defects with at
least one demonstrating row in the context):*

| Dataset / mode | full | sql | hybrid |
|---|---|---|---|
| Strategy / controlled | 1.00 | 0.00 | 0.50 |
| Strategy / free-range | 1.00 | 0.00 | 0.75 |
| Minecraft / controlled | 1.00 | 0.00 | 0.75 |
| Minecraft / free-range | 1.00 | 0.00 | 0.50 |

By inspection of the SQL summaries (`out/context.md`): all 5 strategy-game
defects are visible in the aggregates alone (build_barracks wood delta 0;
sell_wood gold delta +25 for every sale while wood delta varies −5 to −10;
sell_wood → buy_wood is the agent's top transition, 11 times; agent win rate
1.0 vs 0.8 in 11.6 vs 13.6 turns; 6 vs 13 distinct actions). For Minecraft
only 1 of 6 is clearly visible (pacing: mean 0.56 s vs 4.66 s between
actions); camera snapping is only hinted at by round extremes; harvest tier,
eating at full hunger, speed and the shovel inconsistency are not visible.

The first evaluation run found hybrid coverage of 0.50 in all four cells
because 11 of 12 retrieved agent rows were identical `buy_wood` turns. Capping
rows per action at 3 (change C9) raised the mean from 0.50 to 0.625 at the
same token cost (`eval/results/final/previous_run_hybrid_v1_runs.csv`). The cap
also cost something: the human shovel rows (events 69, 72, 84) no longer fit in
Minecraft/controlled.

**Interpretation.** The defect type decides which context works. Defects that
are *statistical* (a delta that is always zero, a constant payout, a loop, a
win rate) survive aggregation and are arguably easier for an LLM to spot in a
table than in raw rows. Defects that are *a single bad combination of fields*
(this tool on this ore succeeded) disappear in aggregates and need raw rows,
which is what the hybrid retrieval adds, but top-k retrieval is lossy. Full
context keeps everything but, as the Phase 2 OpenAI report shows, a large
input plus a small output budget can truncate the report, which is an accuracy
failure of its own.

**Limitations and threats.**
- No real report was produced for the SQL or hybrid strategies, so recall per
  strategy is not measured; evidence coverage is a necessary condition, not
  proof that an LLM would report the defect.
- Baseline recall rests on two reports from two different providers, n = 1
  each; LLM output is nondeterministic.
- Keyword scoring misses paraphrases and can credit a passing mention (the one
  disagreement was a paraphrase); false positives are only judged by hand.
- One synthetic strategy game and one short Minecraft session, both designed
  with planted defects; real telemetry is noisier.
- TF-IDF matches words, not meaning: retrieval depends on the brief using the
  same vocabulary as the logs (ADR-002).

**Supported conclusions.**
- Phase 2's full-context design can lose accuracy through truncation; the
  truncation is now detected and reported on every run.
- SQL aggregates preserve every planted statistical defect in the strategy
  data and lose most field-combination defects in the Minecraft data.
- Hybrid retrieval keeps demonstrating rows for 50–75% of row-backed defects
  at 17–19% of the full-context tokens on Minecraft.

**Not yet supported.**
- That SQL or hybrid reports reach the same recall as full context.
- Any false-positive rate per strategy.

### Q3. How cheaply can the system be extended?

**Observed results** (`eval/extensibility.py`, from git):

| Change | Files added | Files modified | Lines added | Existing classes modified |
|---|---|---|---|---|
| JSON dataset adapter (`[ext:json-adapter]`) | 2 | 0 | 100 | **0** |
| Anthropic provider (`[ext:anthropic-provider]`) | 2 | 0 | 75 | **0** |
| Phase 2 provider switch Gemini → OpenAI (no port) | 0 | 6 | 36 | 1 (`LLMConnector`) |

**Interpretation.** With auto-discovered adapter and provider packages, both
extensions were pure additions (the class plus its test). Before the port, a
provider change edited the class that also held every prompt, plus config and
docs.

**Limitations and threats.** Both extensions were written by the same author
who designed the extension points, right after designing them, so they
represent a best case. The Phase 2 comparison is one commit with a slightly
different scope. "Classes modified" counts classes whose old line range was
touched; it does not count behavioural coupling. Docs and README were updated
in separate commits and are not counted.

**Supported conclusions.** The target of 0 existing classes modified was met
for both planned extensions.

**Not yet supported.** That the extension points are cheap for extensions we
did not plan for (for example a streaming provider API or a binary log
format), or for other developers.

### Q4. Is the core testable without the UI or a live LLM?

**Observed results.** 43 tests pass, 0 fail, 0 skipped, in about 1 second
(1.4 s wall clock including start-up), with no network and no API key. The
suite covers adapters, store aggregates, each strategy's context, the
`DataConnector` end to end in 2 modes × 3 strategies, the CLI, the API guard,
provider selection and a Streamlit `AppTest` run from the Free-Range screen to
the Results screen. The import-boundary check finds **0** layer violations
(Phase 2 had one: `PlaytestSet` imported Streamlit).

**Interpretation.** The provider port plus the fake provider is what made the
core testable; the layer check keeps it that way.

**Limitations and threats.** No test exercises a real provider; the OpenAI and
Anthropic adapters are only checked for discovery and for failing clearly
without a key. Line coverage was not measured. The UI smoke test sets session
state directly instead of uploading files (Streamlit's test harness cannot
upload).

**Supported conclusions.** The whole pipeline, including the UI path, runs
and is checked offline in about a second.

**Not yet supported.** That the real provider adapters work against the live
APIs (the OpenAI call shape is carried over from the Phase 2 branch, which did
run; the Anthropic adapter has never made a live call).

### Q5. How do cost and latency grow as the logs grow?

**Observed results** (strategy CSV, free-range, estimated input tokens):

| Size | full | sql | hybrid | sql vs full |
|---|---|---|---|---|
| 1x (126 turns) | 2,336 | 3,386 | 4,456 | 145% |
| 5x (630 turns) | 9,499 | 3,420 | 4,519 | 36% |
| 20x (2,520 turns) | 36,812 | 3,461 | 4,563 | 9% |

Full context grows linearly (15.8× from 1x to 20x); SQL grows 2% and hybrid
2%. Pipeline overhead at 20x: 43 ms (full), 103 ms (sql), 160 ms (hybrid).
Estimated input cost at 20x with Opus 5.5: $0.147 full vs $0.014 sql.

**Interpretation.** Aggregate size depends on the number of distinct actions
and fields, not rows, so it is flat; the crossover with full context lies
between 1x and 5x for this game (roughly 300–400 turns). The retrieval
overhead grows with rows but stays far below typical LLM latency (seconds).

**Limitations and threats.** The scaled fixtures are copies, so the number of
distinct actions does not grow as it would with real, more varied logs;
aggregate tables would grow somewhat with real data. LLM latency vs size was
not measured.

**Supported conclusions.** Input tokens for SQL and hybrid stay nearly
constant from 1x to 20x while full context grows linearly.

**Not yet supported.** How LLM latency and accuracy change with size.

## 4. Testbed findings: human vs agent play

From the aggregates and the verified ground truth (not from LLM output):

- **Strategy game.** The agent wins 5 of 5 games in 11.6 turns on average
  (humans 4 of 5 in 13.6) by repeating sell_wood → buy_wood, building one
  barracks and rushing. It uses 6 distinct actions against the humans' 13 and
  never explores, retreats or gathers wood or food. Both groups hit the same
  two economy bugs (buildings cost no wood; selling wood pays a flat 25 gold),
  but only the agent exploits the second one.
- **Minecraft.** The agent acts about 8× faster (0.56 s vs 4.66 s mean between
  actions), snaps its camera to 45°/15° steps, exceeds the sprint-jump speed
  limit 7 times (up to 12.0 blocks/s) and, like the human, mines iron ore with
  a wooden pickaxe and eats at full hunger successfully, which vanilla rules
  forbid.

## 5. Summary of what the evidence supports

| Supported | Not yet supported |
|---|---|
| SQL/hybrid send 10–17% of full-context input tokens on verbose logs, and stay flat as logs grow 20× | That they lower end-to-end latency or total cost (output tokens, LLM latency) |
| Full context is cheapest on very small logs (crossover between 1x and 5x here) | Per-strategy recall and false-positive rate with a real LLM |
| Aggregates preserve statistical defects; field-combination defects need raw rows; hybrid keeps rows for 50–75% of them | That an LLM reports every defect whose evidence is in context |
| Both planned extensions touched 0 existing classes | Extension cost for unplanned extensions or other developers |
| The full pipeline is tested offline in ~1 s with 0 layer violations | That the Anthropic adapter works against the live API |
| Phase 2's design truncated a real report; truncation is now detected | Generalisation beyond two small, synthetic-style datasets |

## 6. Completing the evaluation with a real provider

```bash
cp .env.example .env    # set OPENAI_API_KEY and/or ANTHROPIC_API_KEY
python -m eval.run_eval --provider openai --repeats 5            # prints the estimate and stops
python -m eval.run_eval --provider openai --repeats 5 --yes      # 60 base + 18 scaling calls
```

This fills `llm_latency_*`, `output_tokens`, `est_cost_median`,
`recall_mean` and `truncated_rate` per strategy, adds the LLM-latency and
recall charts, and saves every report for the manual false-positive check
(spot-check at least 5). Use `--datasets strategy` and `--skip-scaling` to
cut cost. The conclusions in the right-hand column above should be revisited
with those numbers before they go into the final report.
