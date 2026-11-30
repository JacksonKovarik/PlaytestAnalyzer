"""
PlaytestAnalyzer CLI — the same pipeline as the Streamlit app, without the UI.

Examples (run from the repository root):

    # offline, no API key needed
    python -m playtestanalyzer analyze --preset strategy --mode freerange --strategy hybrid

    # your own files
    python -m playtestanalyzer analyze --human h.csv --agent a.csv --game "My Game" \
        --mode freerange --game-params "Turn-based ..." --strategy sql --provider openai

    # context size of every strategy side by side
    python -m playtestanalyzer compare --preset minecraft
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from connectors.providers import available_providers, default_provider_name  # noqa: E402
from controllers.data_connector import DataConnector  # noqa: E402
from models.playtest_set import PlaytestSet  # noqa: E402
from playtestanalyzer.presets import PRESETS  # noqa: E402
from strategies import available_strategies  # noqa: E402


def _inputs(args) -> tuple[PlaytestSet, dict | None, dict | None]:
    preset = PRESETS.get(args.preset) if args.preset else None
    human = args.human or (preset and preset["human"])
    agent = args.agent or (preset and preset["agent"])
    if not human or not agent:
        sys.exit("error: pass --preset, or both --human and --agent")
    pset = PlaytestSet.from_paths(
        human, agent,
        game_name=args.game or (preset["game_name"] if preset else Path(human).stem),
        test_date=args.date or (preset["test_date"] if preset else ""),
    )
    goal = dict(preset["goal_data"]) if preset else None
    bounds = dict(preset["bounds_data"]) if preset else None
    if args.target or args.criteria:
        goal = {"target_problem": args.target or "", "success_criteria": args.criteria or "",
                "focus_areas": [], "context": ""}
    if args.game_params:
        bounds = {"game_parameters": args.game_params, "priority_hint": args.priority or "",
                  "max_findings": args.max_findings}
    if args.mode == "controlled" and not goal:
        sys.exit("error: controlled mode needs --target and --criteria (or a --preset)")
    if args.mode == "freerange" and not bounds:
        sys.exit("error: freerange mode needs --game-params (or a --preset)")
    return pset, goal, bounds


def cmd_analyze(args) -> int:
    pset, goal, bounds = _inputs(args)
    connector = DataConnector(provider=args.provider or default_provider_name())
    result = connector.run_analysis(
        playtest_set=pset, mode=args.mode, goal_data=goal, bounds_data=bounds,
        effort_level=args.effort, strategy=args.strategy,
    )
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(result["report"])
    (out / "context.md").write_text(result["context"])
    (out / "run.json").write_text(json.dumps(
        {"metadata": result["metadata"], "metrics": result["metrics"]}, indent=2))
    m = result["metrics"]
    print(result["report"])
    print("-" * 70)
    est = " (estimated)" if m["tokens_are_estimates"] else ""
    print(f"provider={m['provider']} model={m['model']} strategy={m['strategy']} mode={m['mode']}")
    print(f"input tokens{est}: {m['input_tokens']:,}  output tokens{est}: {m['output_tokens']:,}  "
          f"context: {m['context_chars']:,} chars")
    print(f"latency: pipeline {m['pipeline_latency_s']:.3f}s  llm {m['llm_latency_s']:.3f}s  "
          f"total {m['total_latency_s']:.3f}s  truncated={m['truncated']}")
    print(f"wrote {out / 'report.md'}, {out / 'run.json'}, {out / 'context.md'}")
    return 0


def cmd_compare(args) -> int:
    pset, goal, bounds = _inputs(args)
    connector = DataConnector(provider="fake")
    rows = []
    for name in sorted(available_strategies(), key=["full", "sql", "hybrid"].index):
        r = connector.run_analysis(playtest_set=pset, mode=args.mode, goal_data=goal,
                                   bounds_data=bounds, strategy=name)["metrics"]
        rows.append(r)
    base = rows[0]["context_tokens_est"]
    print(f"{'strategy':<8} {'context chars':>14} {'~tokens':>9} {'vs full':>8} {'pipeline s':>11}")
    for r in rows:
        print(f"{r['strategy']:<8} {r['context_chars']:>14,} {r['context_tokens_est']:>9,} "
              f"{r['context_tokens_est'] / base:>7.0%} {r['pipeline_latency_s']:>11.3f}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m playtestanalyzer", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("analyze", cmd_analyze), ("compare", cmd_compare)):
        p = sub.add_parser(name)
        p.set_defaults(fn=fn)
        p.add_argument("--preset", choices=sorted(PRESETS), help="bundled sample dataset + brief")
        p.add_argument("--human", help="human playtest file (.csv/.json/.txt/.log)")
        p.add_argument("--agent", help="agent playtest file")
        p.add_argument("--game", help="game name")
        p.add_argument("--date", help="test date YYYY-MM-DD")
        p.add_argument("--mode", choices=["controlled", "freerange"], default="freerange")
        p.add_argument("--target", help="controlled mode: target problem")
        p.add_argument("--criteria", help="controlled mode: success criteria")
        p.add_argument("--game-params", help="free-range mode: game rules and systems")
        p.add_argument("--priority", help="free-range mode: priority hint")
        p.add_argument("--max-findings", type=int, default=10)
    a = sub.choices["analyze"]
    a.add_argument("--strategy", choices=sorted(available_strategies()), default="hybrid")
    a.add_argument("--provider", choices=sorted(available_providers()),
                   help="default: a real provider if its API key is set, else 'fake'")
    a.add_argument("--effort", choices=["low", "medium", "high"], default="medium")
    a.add_argument("--out-dir", default="out", help="where report.md and run.json go")
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
