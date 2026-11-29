# Demo script (about 5 minutes)

Written for classmates who have not followed the project. Rehearse both the
live path and the offline fallback once.

## Before class

```bash
source .venv/bin/activate
python -m pytest -q                      # should say 43 passed
bash scripts/demo.sh > /dev/null         # warms caches, builds the 5x/20x fixtures
streamlit run app.py                     # leave it open in a browser tab
```

For real reports put `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in `.env` and
check `API_MAX_CALLS_PER_DAY` leaves room for 3 or 4 calls. Without a key the
same steps run with the fake provider; say so on screen.

## 1. The problem (30 s, slide)

Studios run AI agents as playtesters. Their logs are big and look nothing like
human play. PlaytestAnalyzer puts a human log and an agent log side by side and
asks an LLM what differs, what the agent exploited and what looks like a bug.
The question we studied: how much of each log does the LLM actually need?

## 2. Upload and pick a mode (30 s, browser)

1. Game name `Minecraft`, upload `sample_data/minecraft_human_playtest.json`
   and `sample_data/minecraft_agent_playtest.json`, Continue.
2. Choose **Free-Range**. Paste the game parameters from
   `playtestanalyzer/presets.py` (`minecraft` → `game_parameters`).

## 3. Baseline run (60 s)

Run options: strategy **full**, provider **openai/anthropic** (or **fake**).
Run Analysis. On the Results screen point at the metrics panel: about 29,000
input tokens, because both raw files are sent.

## 4. Hybrid run (60 s)

Adjust Parameters → strategy **hybrid** → Run. Input tokens drop to about
5,000 (17%). Scroll the report: the harvest-tier bug (iron ore mined with a
wooden pickaxe) is still cited, because the retrieved rows include agent events
68 and 72 and human event 76. With the fake provider, open
`out/demo/context.md` from step 5 instead to show those rows.

## 5. Terminal (60 s)

```bash
bash scripts/demo.sh            # or: bash scripts/demo.sh anthropic
```

Point at: tests passing offline; the 1x → 20x table (full grows to ~36k
tokens, sql/hybrid stay ~3–4k); the extensibility lines (JSON adapter and
Anthropic provider: 2 files added, 0 existing classes modified, versus the
Phase 2 provider switch that modified 6 files and the `LLMConnector` class).

## 6. Results and limits (30 s, slide)

Open `eval/results/final/summary.md` (tables and charts used on the results
slides) and close with what the evidence does not show yet (see
`docs/evaluation/final_evaluation.md`, section 6).

## Fallback if the network or API fails

- In the UI pick provider **fake**; everything except the report text works.
- `bash scripts/demo.sh` is fully offline.
- Show the recorded real reports in `eval/reference_reports/` and the recorded
  evaluation in `eval/results/final/`.
