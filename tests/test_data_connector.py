import io

import pytest

from controllers.data_connector import DataConnector
from playtestanalyzer.presets import PRESETS

P = PRESETS["strategy"]


@pytest.mark.parametrize("strategy", ["full", "sql", "hybrid"])
@pytest.mark.parametrize("mode", ["controlled", "freerange"])
def test_end_to_end_with_fake_provider(csv_set, strategy, mode):
    result = DataConnector(provider="fake").run_analysis(
        playtest_set=csv_set, mode=mode, strategy=strategy,
        goal_data=P["goal_data"], bounds_data=P["bounds_data"],
    )
    m = result["metrics"]
    assert m["provider"] == "fake" and m["strategy"] == strategy and m["mode"] == mode
    assert m["human_events"] == 68 and m["agent_events"] == 58
    assert m["input_tokens"] > m["context_tokens_est"] > 0
    assert "fake provider" in result["report"]
    assert ("CONTROLLED" if mode == "controlled" else "FREE-RANGE") in result["report"]


def test_streamlit_style_file_objects_still_work():
    class Upload(io.BytesIO):
        def __init__(self, path):
            super().__init__(path.read_bytes())
            self.name = path.name
    result = DataConnector(provider="fake").run_analysis(
        human_file=Upload(P["human"]), agent_file=Upload(P["agent"]),
        game_name="g", test_date="2026-01-01", mode="freerange",
        goal_data=None, bounds_data=P["bounds_data"], strategy="sql",
    )
    assert result["metadata"]["human_file_name"] == "human_sessions.csv"


def test_bad_mode_and_missing_parameters_raise(csv_set):
    dc = DataConnector(provider="fake")
    with pytest.raises(ValueError):
        dc.run_analysis(playtest_set=csv_set, mode="other", goal_data=None, bounds_data=None)
    with pytest.raises(ValueError):
        dc.run_analysis(playtest_set=csv_set, mode="controlled", goal_data=None, bounds_data=None)


def test_unknown_format_needs_full_strategy():
    from models.playtest_set import PlaytestSet
    pset = PlaytestSet(human_bytes=b"x", human_name="h.bin", agent_bytes=b"y", agent_name="a.bin", game_name="g")
    dc = DataConnector(provider="fake")
    with pytest.raises(ValueError):
        dc.run_analysis(playtest_set=pset, mode="freerange", goal_data=None,
                        bounds_data={"game_parameters": "g"}, strategy="hybrid")
    ok = dc.run_analysis(playtest_set=pset, mode="freerange", goal_data=None,
                         bounds_data={"game_parameters": "g"}, strategy="full")
    assert ok["metrics"]["human_events"] == 0
