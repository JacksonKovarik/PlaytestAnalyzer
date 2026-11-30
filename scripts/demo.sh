#!/usr/bin/env bash
# Scripted class demo (terminal half). Runs offline unless a provider is given:
#   bash scripts/demo.sh             # fake provider, no key needed
#   bash scripts/demo.sh anthropic   # real reports (needs ANTHROPIC_API_KEY)
set -euo pipefail
cd "$(dirname "$0")/.."
PROVIDER="${1:-fake}"
PY="${PY:-python}"

step() { printf '\n\033[1m== %s ==\033[0m\n' "$*"; }

step "1. Tests pass offline (no network, no API key)"
$PY -m pytest -q

step "2. How much context each strategy sends (Minecraft logs)"
$PY -m playtestanalyzer compare --preset minecraft

step "3. Same comparison as the logs grow 1x -> 20x (turn-based CSVs)"
$PY -m eval.generate_fixtures --scales 5 20 >/dev/null
for s in 1 5 20; do
  if [ "$s" = 1 ]; then H=sample_data/human_sessions.csv; A=sample_data/agent_sessions.csv
  else H=eval/fixtures/strategy_${s}x/human_sessions.csv; A=eval/fixtures/strategy_${s}x/agent_sessions.csv; fi
  echo "-- ${s}x"
  $PY -m playtestanalyzer compare --human "$H" --agent "$A" --game "Project Nova" \
      --game-params "Turn-based strategy game" --priority "economy exploits"
done

step "4. Full analysis with the hybrid strategy (provider: $PROVIDER)"
$PY -m playtestanalyzer analyze --preset minecraft --mode controlled --strategy hybrid \
    --provider "$PROVIDER" --out-dir out/demo | tail -5
echo "Retrieved evidence rows sent to the LLM:"
grep -E "^- \[(agent|human)\].*iron_ore" out/demo/context.md | cut -c1-140 | head -4

step "5. Extending the system touched zero existing classes"
$PY -m eval.extensibility | $PY -c "import sys,ast
for line in sys.stdin:
    r = ast.literal_eval(line)
    print(f\"{r['change']:<52} files added {r.get('files_added')}, modified {r.get('files_modified')}, existing classes modified {r.get('existing_classes_modified')}\")"

step "6. Recorded evaluation summary"
echo "open eval/results/final/summary.md and docs/evaluation/final_evaluation.md"
