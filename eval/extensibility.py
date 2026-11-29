"""
GQM Q3: how cheaply can the system be extended?

Finds the isolated extension commits by their message tag and measures, from
git, the files added, files modified, lines added, and how many classes that
already existed before the commit were changed (target: 0).
"""

from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAGS = {
    "json-adapter": "[ext:json-adapter]",
    "anthropic-provider": "[ext:anthropic-provider]",
}


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def find_commit(tag: str) -> str | None:
    out = _git("log", "--format=%H", "-F", "--grep", tag).split()
    return out[0] if out else None


def _changed_old_lines(sha: str, path: str) -> set[int]:
    diff = _git("diff", "-U0", f"{sha}^", sha, "--", path)
    lines = set()
    for m in re.finditer(r"^@@ -(\d+)(?:,(\d+))? \+", diff, flags=re.M):
        start, count = int(m.group(1)), int(m.group(2) or 1)
        lines.update(range(start, start + max(count, 1)))
    return lines


def _classes_touched(sha: str, path: str) -> list[str]:
    if not path.endswith(".py"):
        return []
    try:
        old = _git("show", f"{sha}^:{path}")
    except subprocess.CalledProcessError:
        return []
    changed = _changed_old_lines(sha, path)
    touched = []
    for node in ast.walk(ast.parse(old)):
        if isinstance(node, ast.ClassDef):
            if changed & set(range(node.lineno, (node.end_lineno or node.lineno) + 1)):
                touched.append(node.name)
    return touched


# Phase 2 comparison point: the Gemini -> OpenAI switch (commit 8f3ca4c on
# feature/codex) was a provider change made before the LLMProvider port existed.
BASELINES = {
    "phase2 provider switch (Gemini -> OpenAI, no port)": "8f3ca4c",
}


def measure(tag: str, sha: str | None = None) -> dict:
    sha = sha or find_commit(tag)
    if not sha:
        return {"tag": tag, "commit": None}
    sha = _git("rev-parse", sha).strip()
    added, modified, lines_added, classes = [], [], 0, []
    for line in _git("diff", "--numstat", f"{sha}^", sha).splitlines():
        a, _, path = line.split("\t")
        lines_added += int(a) if a.isdigit() else 0
    for line in _git("diff", "--name-status", f"{sha}^", sha).splitlines():
        status, path = line.split("\t")[0], line.split("\t")[-1]
        if status.startswith("A"):
            added.append(path)
        else:
            modified.append(path)
            classes += [f"{path}:{c}" for c in _classes_touched(sha, path)]
    return {
        "tag": tag, "commit": sha[:7],
        "files_added": len(added), "files_modified": len(modified),
        "lines_added": lines_added, "existing_classes_modified": len(classes),
        "added": added, "modified": modified, "classes": classes,
        "stat": _git("show", "--stat", "--format=", sha).strip(),
    }


def measure_all() -> list[dict]:
    rows = [{"change": name, **measure(tag)} for name, tag in TAGS.items()]
    for name, sha in BASELINES.items():
        try:
            rows.append({"change": name, **measure(sha, sha)})
        except subprocess.CalledProcessError:
            rows.append({"change": name, "tag": sha, "commit": None})
    return rows


if __name__ == "__main__":
    for row in measure_all():
        print(row)
