"""
Evaluation harness — one command produces every number the final evaluation
and the slides use.

    python -m eval.run_eval                                # offline (fake provider)
    python -m eval.run_eval --provider openai --repeats 5 --yes
    python -m eval.run_eval --provider anthropic --repeats 5 --yes
    python -m eval.run_eval --provider gemini --repeats 5 --yes

Run matrix: datasets x {full, sql, hybrid} x {controlled, freerange} x repeats,
plus a scaling sweep on 5x and 20x synthetic copies of the turn-based CSVs.
Writes eval/results/<timestamp>/ (or --out): runs.csv, summary.md, meta.json,
reports/*.md and charts/*.png.

With a real provider the harness prints a worst-case cost estimate first and
stops unless --yes is given.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import platform
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import yaml  # noqa: E402
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from connectors.llm_connector import LLMConnector  # noqa: E402
from controllers.data_connector import DataConnector  # noqa: E402
from eval import extensibility  # noqa: E402
from eval.generate_fixtures import OUT as FIXTURES, generate  # noqa: E402
from eval.scoring import evidence_coverage, found_defects, load_ground_truth  # noqa: E402
from models.playtest_set import PlaytestSet  # noqa: E402
from playtestanalyzer.presets import PRESETS  # noqa: E402

STRATEGIES = ["full", "sql", "hybrid"]
MODES = ["controlled", "freerange"]
SCALES = [5, 20]
PRICES = yaml.safe_load((Path(__file__).parent / "prices.yaml").read_text())


# ── Plan ──────────────────────────────────────────────────────────────────────

def plan(datasets, repeats, scaling_repeats, skip_scaling):
    runs = []
    for ds in datasets:
        for strat in STRATEGIES:
            for mode in MODES:
                for rep in range(1, repeats + 1):
                    runs.append(dict(dataset=ds, scale=1, strategy=strat, mode=mode, rep=rep))
    if not skip_scaling and "strategy" in datasets:
        for scale in SCALES:
            for strat in STRATEGIES:
                for rep in range(1, scaling_repeats + 1):
                    runs.append(dict(dataset="strategy", scale=scale, strategy=strat,
                                     mode="freerange", rep=rep))
    return runs


def playtest_set_for(ds: str, scale: int) -> PlaytestSet:
    p = PRESETS[ds]
    if scale == 1:
        human, agent = p["human"], p["agent"]
    else:
        d = FIXTURES / f"strategy_{scale}x"
        human, agent = d / "human_sessions.csv", d / "agent_sessions.csv"
    return PlaytestSet.from_paths(human, agent, game_name=p["game_name"], test_date=p["test_date"])


def price_for(provider: str, model: str) -> dict | None:
    return PRICES.get(f"{provider}:{model}")


def cost(price, tin, tout) -> float | None:
    if not price:
        return None
    return round(tin / 1e6 * price["input"] + tout / 1e6 * price["output"], 5)


# ── Stats helpers ─────────────────────────────────────────────────────────────

def median(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def p95(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)]   # nearest-rank


def fmt(v, digits=2):
    if v is None or v == "":
        return "n/a"
    if isinstance(v, float):
        return f"{v:,.{digits}f}"
    return f"{v:,}"


def fmt_row(r, digits=3):
    return {k: (fmt(v, digits) if v is None or isinstance(v, float) else
                (f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else v)) for k, v in r.items()}


def md_table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows]
    return "\n".join(out)


# ── Q4 ────────────────────────────────────────────────────────────────────────

def run_tests() -> dict:
    start = time.perf_counter()
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                          cwd=ROOT, capture_output=True, text=True)
    wall = time.perf_counter() - start
    tail = proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr[-300:]
    passed = int(m.group(1)) if (m := re.search(r"(\d+) passed", tail)) else 0
    failed = int(m.group(1)) if (m := re.search(r"(\d+) failed", tail)) else 0
    skipped = int(m.group(1)) if (m := re.search(r"(\d+) skipped", tail)) else 0
    sys.path.insert(0, str(ROOT / "tests"))
    from tests.test_architecture import violations
    return {"passed": passed, "failed": failed, "skipped": skipped, "summary_line": tail,
            "wall_s": round(wall, 2), "layer_violations": violations(),
            "network_used": False}


# ── Charts ────────────────────────────────────────────────────────────────────

def charts(out: Path, base_summary, scaling, has_recall) -> list[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    cdir = out / "charts"
    cdir.mkdir(exist_ok=True)
    made = []
    colors = {"full": "#7a7a7a", "sql": "#2f6db5", "hybrid": "#d0782a"}

    def bar(metric, title, ylabel, fname):
        datasets = sorted({r["dataset"] for r in base_summary})
        fig, axes = plt.subplots(1, len(datasets), figsize=(5 * len(datasets), 3.6), squeeze=False)
        for ax, ds in zip(axes[0], datasets):
            rows = [r for r in base_summary if r["dataset"] == ds and r["mode"] == "freerange"]
            vals = [r[metric] or 0 for r in rows]
            ax.bar([r["strategy"] for r in rows], vals, color=[colors[r["strategy"]] for r in rows])
            ax.set_title(f"{ds} (free-range)")
            ax.set_ylabel(ylabel)
            for i, v in enumerate(vals):
                ax.annotate(f"{v:,.0f}" if v >= 10 else f"{v:.2f}", (i, v), ha="center", va="bottom", fontsize=8)
        fig.suptitle(title)
        fig.tight_layout()
        fig.savefig(cdir / fname, dpi=150)
        plt.close(fig)
        made.append(fname)

    bar("input_tokens_median", "Input tokens per query by strategy", "input tokens (median)", "tokens_by_strategy.png")
    if has_recall:   # real provider runs only; fake latency is meaningless
        bar("llm_latency_median", "LLM latency by strategy", "seconds (median)", "latency_by_strategy.png")
    bar("pipeline_latency_median", "Pipeline latency (ingest + retrieval) by strategy",
        "seconds (median)", "pipeline_latency_by_strategy.png")
    if has_recall:
        bar("recall_mean", "Recall of seeded defects by strategy", "recall (mean)", "recall_by_strategy.png")

    if scaling:
        fig, ax = plt.subplots(figsize=(5.5, 3.6))
        for strat in STRATEGIES:
            pts = sorted((r["scale"], r["input_tokens_median"]) for r in scaling if r["strategy"] == strat)
            ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", label=strat, color=colors[strat])
        ax.set_xlabel("dataset size (x base)")
        ax.set_ylabel("input tokens (median)")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks([1, 5, 20])
        ax.set_xticklabels(["1x", "5x", "20x"])
        ax.legend()
        ax.set_title("Input tokens vs dataset size")
        fig.tight_layout()
        fig.savefig(cdir / "tokens_vs_size.png", dpi=150)
        plt.close(fig)
        made.append("tokens_vs_size.png")
    return made


# ── Main ──────────────────────────────────────────────────────────────────────

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--provider", default="fake", help="fake | openai | anthropic | gemini")
    ap.add_argument("--repeats", type=int, default=None, help="repeats per cell (default 5 real, 3 fake)")
    ap.add_argument("--scaling-repeats", type=int, default=3)
    ap.add_argument("--datasets", nargs="+", default=["strategy", "minecraft"], choices=sorted(PRESETS))
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--skip-scaling", action="store_true")
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--out", help="output folder (default eval/results/<timestamp>)")
    ap.add_argument("--yes", action="store_true", help="confirm paid API calls")
    args = ap.parse_args(argv)

    fake = args.provider == "fake"
    repeats = args.repeats or (3 if fake else 5)
    if not all((FIXTURES / f"strategy_{s}x").exists() for s in SCALES):
        generate(SCALES)
    runs = plan(args.datasets, repeats, args.scaling_repeats, args.skip_scaling)
    gt = load_ground_truth()

    connector = DataConnector(provider=args.provider)
    model = getattr(connector.provider, "model", getattr(connector.provider, "MODEL", "?"))
    price = price_for(args.provider, model)

    # Cost estimate (worst case: every call uses its full output budget).
    if not fake:
        est_in = 0
        dry = DataConnector(provider="fake")
        for r in runs:
            m = dry.run_analysis(playtest_set=playtest_set_for(r["dataset"], r["scale"]), mode=r["mode"],
                                 goal_data=PRESETS[r["dataset"]]["goal_data"],
                                 bounds_data=PRESETS[r["dataset"]]["bounds_data"],
                                 strategy=r["strategy"], effort_level=args.effort)["metrics"]
            est_in += m["input_tokens"]
        est_out = len(runs) * LLMConnector.EFFORT_CONFIG[args.effort]["max_tokens"]
        est = cost(price, est_in, est_out)
        print(f"{len(runs)} calls to {args.provider}:{model}; ~{est_in:,} input tokens, "
              f"<= {est_out:,} output tokens; estimated worst case "
              f"{'$' + format(est, '.2f') if est is not None else '(no price in eval/prices.yaml)'}")
        if not args.yes:
            print("Re-run with --yes to make these calls.")
            return 1
        # ApiGuard's cooldown and daily cap apply to every call; raise them for the sweep.
        import os
        os.environ.setdefault("API_MIN_SECONDS_BETWEEN_CALLS", "0")
        os.environ.setdefault("API_MAX_CALLS_PER_DAY", str(len(runs) + 10))
        connector = DataConnector(provider=args.provider)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) if args.out else Path(__file__).parent / "results" / f"{stamp}-{args.provider}"
    (out / "reports").mkdir(parents=True, exist_ok=True)

    rows = []
    for i, r in enumerate(runs, start=1):
        pset = playtest_set_for(r["dataset"], r["scale"])
        p = PRESETS[r["dataset"]]
        try:
            res = connector.run_analysis(playtest_set=pset, mode=r["mode"], goal_data=p["goal_data"],
                                         bounds_data=p["bounds_data"], strategy=r["strategy"],
                                         effort_level=args.effort)
        except Exception as exc:  # keep the sweep going; record the failure
            rows.append({**r, "error": str(exc)[:200]})
            print(f"[{i}/{len(runs)}] {r} FAILED: {exc}")
            continue
        m = res["metrics"]
        run_id = f"{r['dataset']}-{r['scale']}x-{r['strategy']}-{r['mode']}-{r['rep']}"
        (out / "reports" / f"{run_id}.md").write_text(res["report"])
        hits = [] if fake else found_defects(res["report"], gt[r["dataset"]])
        ev_hit, ev_of = evidence_coverage(res["context"], r["strategy"], gt[r["dataset"]])
        rows.append({
            **r, "run_id": run_id, "provider": m["provider"], "model": m["model"],
            "input_tokens": m["input_tokens"], "output_tokens": m["output_tokens"],
            "tokens_are_estimates": m["tokens_are_estimates"],
            "context_chars": m["context_chars"], "context_tokens_est": m["context_tokens_est"],
            "llm_latency_s": m["llm_latency_s"], "pipeline_latency_s": m["pipeline_latency_s"],
            "total_latency_s": m["total_latency_s"], "truncated": m["truncated"],
            "recall": None if fake else round(len(hits) / len(gt[r["dataset"]]), 3),
            "defects_found": ";".join(hits),
            "evidence_coverage": round(ev_hit / ev_of, 2) if ev_of else None,
            "est_cost_usd": cost(price, m["input_tokens"], m["output_tokens"]),
            "error": "",
        })
        print(f"[{i}/{len(runs)}] {run_id}: in={m['input_tokens']:,} out={m['output_tokens']:,} "
              f"llm={m['llm_latency_s']:.2f}s" + ("" if fake else f" recall={rows[-1]['recall']}"))

    cols = ["run_id", "dataset", "scale", "strategy", "mode", "rep", "provider", "model",
            "input_tokens", "output_tokens", "tokens_are_estimates", "context_chars",
            "context_tokens_est", "llm_latency_s", "pipeline_latency_s", "total_latency_s",
            "truncated", "recall", "defects_found", "evidence_coverage", "est_cost_usd", "error"]
    with open(out / "runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

    ok = [r for r in rows if not r.get("error")]

    def summarise(group_keys, subset):
        groups = {}
        for r in subset:
            groups.setdefault(tuple(r[k] for k in group_keys), []).append(r)
        out_rows = []
        for key, rs in groups.items():
            out_rows.append({
                **dict(zip(group_keys, key)), "n": len(rs),
                "context_chars": rs[0]["context_chars"],
                "input_tokens_median": median([x["input_tokens"] for x in rs]),
                "input_tokens_p95": p95([x["input_tokens"] for x in rs]),
                "output_tokens_median": median([x["output_tokens"] for x in rs]),
                "llm_latency_median": median([x["llm_latency_s"] for x in rs]),
                "llm_latency_p95": p95([x["llm_latency_s"] for x in rs]),
                "pipeline_latency_median": median([x["pipeline_latency_s"] for x in rs]),
                "est_cost_median": median([x["est_cost_usd"] for x in rs]),
                "evidence_coverage": rs[0]["evidence_coverage"],
                **{f"input_cost_{k.split(':')[1]}": cost(v, median([x["input_tokens"] for x in rs]), 0)
                   for k, v in PRICES.items()},
                "recall_mean": None if fake else round(statistics.mean(x["recall"] for x in rs), 3),
                "truncated_rate": round(sum(bool(x["truncated"]) for x in rs) / len(rs), 2),
            })
        order = {s: i for i, s in enumerate(STRATEGIES)}
        return sorted(out_rows, key=lambda r: tuple(order.get(r.get(k), r.get(k)) for k in group_keys))

    base_summary = summarise(["dataset", "mode", "strategy"], [r for r in ok if r["scale"] == 1])
    scaling = summarise(["scale", "strategy"], [r for r in ok if r["dataset"] == "strategy" and r["mode"] == "freerange"])

    # Reduction vs the full-context baseline
    for r in base_summary:
        full = next(x for x in base_summary if x["dataset"] == r["dataset"] and x["mode"] == r["mode"]
                    and x["strategy"] == "full")
        r["tokens_vs_full"] = f"{r['input_tokens_median'] / full['input_tokens_median']:.0%}"

    reference = []
    for f in sorted((Path(__file__).parent / "reference_reports").glob("*.md")):
        ds = "minecraft" if "minecraft" in f.name else "strategy"
        hits = found_defects(f.read_text(), gt[ds])
        reference.append({"report": f.name, "dataset": ds, "found": len(hits), "of": len(gt[ds]),
                          "recall": round(len(hits) / len(gt[ds]), 2), "defects_found": ", ".join(hits),
                          "chars": len(f.read_text())})

    ext = extensibility.measure_all()
    tests = None if args.skip_tests else run_tests()
    chart_files = charts(out, base_summary, scaling, has_recall=not fake)

    meta = {
        "timestamp": stamp, "provider": args.provider, "model": model, "effort": args.effort,
        "repeats": repeats, "scaling_repeats": args.scaling_repeats, "runs": len(rows),
        "failed_runs": len(rows) - len(ok),
        "git_commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                     capture_output=True, text=True).stdout.strip(),
        "python": platform.python_version(), "platform": platform.platform(),
        "token_counts": "estimated (chars/4)" if fake else "provider-reported usage",
        "total_est_cost_usd": round(sum(r["est_cost_usd"] or 0 for r in ok), 4) if price else None,
    }
    (out / "meta.json").write_text(json.dumps({"meta": meta, "tests": tests, "extensibility": ext}, indent=2))

    # ── summary.md ────────────────────────────────────────────────────────
    S = []
    S.append(f"# Evaluation results — {args.provider} ({model})\n")
    S.append(f"Generated {stamp} from commit `{meta['git_commit']}` by `python -m eval.run_eval "
             f"{' '.join(argv or sys.argv[1:])}`. {len(rows)} runs, {meta['failed_runs']} failed. "
             f"Token counts are {meta['token_counts']}.\n")
    if fake:
        S.append("> **Fake provider:** input-token numbers are chars/4 estimates of the real prompt and "
                 "are valid for comparing strategies. LLM latency, output tokens and recall are not "
                 "meaningful for fake runs and are not reported as findings.\n")
    S.append("## Q1/Q2 — cost, latency and accuracy by strategy (base fixtures)\n")
    price_cols = [f"input_cost_{k.split(':')[1]}" for k in PRICES]
    S.append(md_table([fmt_row(r) for r in base_summary],
                      ["dataset", "mode", "strategy", "n", "context_chars", "input_tokens_median",
                       "input_tokens_p95", "tokens_vs_full", "evidence_coverage", "llm_latency_median",
                       "llm_latency_p95", "pipeline_latency_median", "est_cost_median", "recall_mean",
                       "truncated_rate"]))
    S.append("\n`evidence_coverage`: share of ground-truth defects (with demonstrating raw rows) for which "
             "the context still contains at least one such row. `est_cost_median` uses the provider's "
             "real usage and eval/prices.yaml; it is n/a for fake runs.\n")
    S.append("### Estimated input cost per query at list prices (eval/prices.yaml)\n")
    S.append(md_table([fmt_row(r, 5) for r in base_summary if r["mode"] == "freerange"],
                      ["dataset", "strategy", "input_tokens_median", *price_cols]))
    S.append("\n## Q5 — scaling (turn-based CSV, free-range)\n")
    S.append(md_table([fmt_row(r, 3) for r in scaling],
                      ["scale", "strategy", "n", "context_chars", "input_tokens_median",
                       "evidence_coverage", "llm_latency_median", "pipeline_latency_median",
                       *price_cols]))
    S.append("\n## Q2 — recall of real LLM reports already on file (Phase 2, full-context baseline)\n")
    S.append(md_table(reference, ["report", "dataset", "found", "of", "recall", "chars", "defects_found"]))
    S.append("\n## Q3 — extensibility (from git)\n")
    S.append(md_table(ext, ["change", "commit", "files_added", "files_modified", "lines_added",
                            "existing_classes_modified"]))
    if tests:
        S.append("\n## Q4 — testability\n")
        S.append(f"- pytest: **{tests['passed']} passed, {tests['failed']} failed, {tests['skipped']} skipped** "
                 f"(`{tests['summary_line']}`), wall time {tests['wall_s']} s, no network or API key\n"
                 f"- layer-dependency violations found by the import check: **{len(tests['layer_violations'])}**")
    if chart_files:
        S.append("\n## Charts\n")
        S += [f"![{c}](charts/{c})" for c in chart_files]
    (out / "summary.md").write_text("\n".join(S) + "\n")
    print(f"\nWrote {out}/summary.md, runs.csv, meta.json, {len(chart_files)} charts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
