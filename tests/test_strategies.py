from retrieval.semantic_index import SemanticIndex
from strategies import available_strategies, get_strategy

import pytest

QUERY = "economy exploits sell wood buy wood trade loop"


def test_registry_has_three_strategies():
    assert {"full", "sql", "hybrid"} <= set(available_strategies())
    with pytest.raises(ValueError):
        get_strategy("nope")


def test_full_context_inlines_raw_files(csv_set, csv_store):
    ctx = get_strategy("full").build(playtest_set=csv_set, store=csv_store, query=QUERY)
    assert "<human_dataset>" in ctx.text and "A001,3,sell_wood,115" in ctx.text


def test_sql_summary_has_aggregates_but_no_raw_rows(csv_set, csv_store):
    ctx = get_strategy("sql").build(playtest_set=csv_set, store=csv_store, query=QUERY)
    assert "## Action mix" in ctx.text and "sell_wood -> buy_wood" in ctx.text
    assert "<human_dataset>" not in ctx.text and "A001,3," not in ctx.text


def test_hybrid_adds_relevant_raw_events(csv_set, csv_store):
    ctx = get_strategy("hybrid", k_per_source=5).build(playtest_set=csv_set, store=csv_store, query=QUERY)
    retrieved = [ln for ln in ctx.text.splitlines() if ln.startswith("- [agent]")]
    assert len(retrieved) == 5
    assert all("wood" in ln for ln in retrieved)
    assert ctx.tokens_est == (len(ctx.text) + 3) // 4


def test_semantic_index_ranks_matching_events_first(csv_store):
    hits = SemanticIndex(csv_store.events).search("retreat ambushed", k=3, source="human")
    assert hits and hits[0][1].action in ("retreat", "explore_north")


def test_hybrid_caps_rows_per_action(csv_set, csv_store):
    ctx = get_strategy("hybrid", k_per_source=12, max_per_action=3).build(
        playtest_set=csv_set, store=csv_store, query=QUERY)
    agent_rows = [ln for ln in ctx.text.splitlines() if ln.startswith("- [agent]")]
    actions = [ln.split("action=")[1].split()[0] for ln in agent_rows]
    assert max(actions.count(a) for a in set(actions)) <= 3
    assert len(set(actions)) >= 4
