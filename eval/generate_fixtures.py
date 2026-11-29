"""
Seeded synthetic fixtures for the scaling question (GQM Q5).

Makes N-times-larger copies of the bundled turn-based CSVs: each new session
is a copy of a randomly chosen original session with a new id and a constant
per-session gold offset (multiples of 5), so every per-action delta, and
therefore every seeded defect, is preserved while the raw text grows ~N times.

    python -m eval.generate_fixtures --scales 5 20
"""

from __future__ import annotations

import argparse
import csv
import io
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample_data"
OUT = Path(__file__).resolve().parent / "fixtures"


def scale_csv(text: str, factor: int, seed: int) -> str:
    rng = random.Random(seed)
    rows = list(csv.DictReader(io.StringIO(text)))
    fieldnames = list(rows[0].keys())
    sessions: dict[str, list[dict]] = {}
    for r in rows:
        sessions.setdefault(r["session_id"], []).append(r)
    ids = sorted(sessions)
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=fieldnames, lineterminator="\n")
    w.writeheader()
    for i in range(len(ids) * factor):
        src = ids[i] if i < len(ids) else rng.choice(ids)
        offset = 0 if i < len(ids) else rng.choice([0, 5, 10, 15, 20])
        new_id = src if i < len(ids) else f"{src}_{i:04d}"
        for r in sessions[src]:
            row = dict(r)
            row["session_id"] = new_id
            row["gold"] = str(int(row["gold"]) + offset)
            w.writerow(row)
    return out.getvalue()


def generate(scales: list[int], seed: int = 330) -> list[Path]:
    made = []
    for factor in scales:
        d = OUT / f"strategy_{factor}x"
        d.mkdir(parents=True, exist_ok=True)
        for k, name in enumerate(("human_sessions.csv", "agent_sessions.csv")):
            (d / name).write_text(scale_csv((SAMPLE / name).read_text(), factor, seed + factor * 10 + k))
        made.append(d)
    return made


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scales", type=int, nargs="+", default=[5, 20])
    ap.add_argument("--seed", type=int, default=330)
    for d in generate(**vars(ap.parse_args())):
        print(f"wrote {d}")
