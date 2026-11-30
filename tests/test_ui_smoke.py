"""
Streamlit smoke test: drives the real app script headlessly with AppTest,
from the Free-Range screen through to the Results screen, using the fake
provider.  Skipped if Streamlit is not installed.
"""

import io

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

from conftest import ROOT, SAMPLE  # noqa: E402


class Upload(io.BytesIO):
    def __init__(self, path):
        super().__init__(path.read_bytes())
        self.name = path.name


def test_upload_screen_renders():
    at = st_testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert any("Upload Datasets" in s.value for s in at.subheader)


def test_freerange_run_reaches_results_with_metrics():
    at = st_testing.AppTest.from_file(str(ROOT / "app.py"), default_timeout=30)
    at.session_state["current_screen"] = "freerange"
    at.session_state["analysis_mode"] = "freerange"
    at.session_state["playtest_set"] = {
        "human_file": Upload(SAMPLE / "human_sessions.csv"),
        "agent_file": Upload(SAMPLE / "agent_sessions.csv"),
        "game_name": "Project Nova (Sample)", "test_date": "2026-10-28",
    }
    at.run()
    assert not at.exception
    at.text_area[0].input("Turn-based strategy game with gold, wood and food.").run()
    at.selectbox[0].select("sql").run()        # strategy
    at.selectbox[1].select("fake").run()       # provider
    run_btn = next(b for b in at.button if "Run Analysis" in b.label)
    run_btn.click().run()
    assert not at.exception
    assert at.session_state["current_screen"] == "results", at.session_state["analysis_error"]
    labels = [m.label for m in at.metric]
    assert "Strategy" in labels and any(lbl.startswith("Input tokens") for lbl in labels)
    assert at.session_state["results"]["metrics"]["strategy"] == "sql"
