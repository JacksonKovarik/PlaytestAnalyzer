"""
Layer-boundary check (Q4 metric: dependency violations).

The core (models, adapters, storage, retrieval, strategies, controllers'
DataConnector, LLMConnector) must not import the UI framework, and only the
provider adapters may import an LLM SDK.
"""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UI = {"streamlit"}
LLM_SDKS = {"openai", "anthropic", "google"}

CORE_DIRS = ["models", "adapters", "storage", "retrieval", "strategies"]
CORE_FILES = ["controllers/data_connector.py", "connectors/llm_connector.py",
              "connectors/providers/base.py", "connectors/providers/__init__.py",
              "connectors/providers/fake_provider.py"]


def imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def core_files() -> list[Path]:
    files = [p for d in CORE_DIRS for p in (ROOT / d).rglob("*.py")]
    return files + [ROOT / f for f in CORE_FILES]


def violations() -> list[str]:
    out = []
    for f in core_files():
        bad = imported_roots(f) & (UI | LLM_SDKS)
        if bad:
            out.append(f"{f.relative_to(ROOT)} imports {sorted(bad)}")
    for f in (ROOT / "views").rglob("*.py"):
        bad = imported_roots(f) & LLM_SDKS
        if bad:
            out.append(f"{f.relative_to(ROOT)} imports {sorted(bad)}")
    return out


def test_core_has_no_ui_or_llm_sdk_imports():
    assert violations() == []


@pytest.mark.parametrize("pkg", ["adapters", "strategies", "connectors/providers"])
def test_extension_points_need_no_registry_edits(pkg):
    """Discovery is automatic, so no hand-maintained list of classes exists."""
    init = (ROOT / pkg / "__init__.py").read_text()
    assert "pkgutil.iter_modules" in init
