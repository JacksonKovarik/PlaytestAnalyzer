import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SAMPLE = ROOT / "sample_data"


@pytest.fixture(autouse=True)
def _no_real_keys(monkeypatch):
    """Tests never reach a real LLM: strip keys so auto-selection picks 'fake'."""
    for var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "PLAYTEST_PROVIDER"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def csv_store():
    from adapters.csv_session_adapter import CsvSessionAdapter
    from storage.event_store import EventStore
    store = EventStore()
    a = CsvSessionAdapter()
    store.add_events(a.parse((SAMPLE / "human_sessions.csv").read_bytes(), source="human"))
    store.add_events(a.parse((SAMPLE / "agent_sessions.csv").read_bytes(), source="agent"))
    return store


@pytest.fixture
def csv_set():
    from models.playtest_set import PlaytestSet
    return PlaytestSet.from_paths(SAMPLE / "human_sessions.csv", SAMPLE / "agent_sessions.csv",
                                  game_name="Project Nova (Sample)", test_date="2026-10-28")
