from adapters import adapter_for
from adapters.csv_session_adapter import CsvSessionAdapter
from adapters.text_log_adapter import TextLogAdapter
from conftest import SAMPLE

import pytest


def test_csv_adapter_parses_sample_sessions():
    events = CsvSessionAdapter().parse((SAMPLE / "agent_sessions.csv").read_bytes(), source="agent")
    assert len(events) == 58
    first = events[0]
    assert (first.session_id, first.seq, first.action, first.source) == ("A001", 1, "gather_gold", "agent")
    assert first.fields["gold"] == 70 and first.fields["wood"] == 5
    assert first.event == "game_start" and first.outcome == "ongoing"
    assert {e.session_id for e in events} == {"A001", "A002", "A003", "A004", "A005"}


def test_csv_adapter_rejects_file_without_action_column():
    with pytest.raises(ValueError):
        CsvSessionAdapter().parse(b"a,b\n1,2\n", source="human", filename="x.csv")


def test_text_adapter_one_event_per_non_empty_line():
    events = TextLogAdapter().parse(b"first line\n\n second \n", source="human")
    assert [e.fields["text"] for e in events] == ["first line", "second"]


def test_adapter_for_selects_by_extension():
    assert isinstance(adapter_for("x.CSV", b""), CsvSessionAdapter)
    assert isinstance(adapter_for("x.log", b""), TextLogAdapter)
    assert adapter_for("x.parquet", b"") is None
