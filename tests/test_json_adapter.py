import pytest

from adapters import adapter_for
from adapters.json_session_adapter import JsonSessionAdapter
from conftest import SAMPLE


def test_parses_minecraft_export():
    data = (SAMPLE / "minecraft_agent_playtest.json").read_bytes()
    events = JsonSessionAdapter().parse(data, source="agent")
    assert len(events) == 100
    e = events[0]
    assert (e.session_id, e.seq, e.action) == ("agent_mc_session_001", 1, "mine_block")
    assert e.fields["stats_health"] == 20.0 and e.fields["camera_yaw"] == -90.0
    assert e.fields["action_success"] is True and "player_type" not in e.fields


def test_accepts_events_wrapper_and_is_discovered():
    data = b'{"events": [{"session": "s1", "turn": 1, "action": "build", "gold": 5}]}'
    adapter = adapter_for("log.json", data)
    assert isinstance(adapter, JsonSessionAdapter)
    [e] = adapter.parse(data, source="human")
    assert (e.session_id, e.seq, e.fields) == ("s1", 1, {"gold": 5})


def test_rejects_events_without_action():
    with pytest.raises(ValueError):
        JsonSessionAdapter().parse(b'[{"x": 1}]', source="human")
