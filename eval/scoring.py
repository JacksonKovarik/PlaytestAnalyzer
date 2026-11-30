"""Keyword scoring of a report against eval/ground_truth.yaml (GQM Q2)."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

GROUND_TRUTH = Path(__file__).resolve().parent / "ground_truth.yaml"


def load_ground_truth(path: Path = GROUND_TRUTH) -> dict[str, list[dict]]:
    return yaml.safe_load(path.read_text())


def found_defects(report: str, defects: list[dict]) -> list[str]:
    hits = []
    for d in defects:
        if any(re.search(p, report, flags=re.I) for p in d["patterns"]):
            hits.append(d["id"])
    return hits


def recall(report: str, defects: list[dict]) -> float:
    return len(found_defects(report, defects)) / len(defects) if defects else 0.0


def evidence_coverage(context: str, strategy: str, defects: list[dict]) -> tuple[int, int]:
    """
    Offline proxy for whether a strategy's context still holds the evidence:
    of the defects that have demonstrating raw rows, how many have at least
    one of those rows in the context?  The full-context baseline inlines the
    whole file, so it holds every row by construction; other strategies are
    checked against the rendered '[source] session=S seq=N ' event lines
    (copies in the scaled fixtures, session S_NNNN, count too).
    Aggregate-only defects (no evidence_rows) are excluded.
    """
    with_rows = [d for d in defects if d.get("evidence_rows")]
    if strategy == "full":
        return len(with_rows), len(with_rows)
    hit = 0
    for d in with_rows:
        for ref in d["evidence_rows"]:
            src, sess, seq = ref.split(":")
            # scaled fixtures copy sessions as <id>_NNNN; a copy shows the same defect
            if re.search(rf"\[{src}\] session={re.escape(sess)}(_\d{{4}})? seq={seq} ", context):
                hit += 1
                break
    return hit, len(with_rows)
