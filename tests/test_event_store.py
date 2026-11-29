def _delta(store, source, action, key):
    rows = [r for r in store.action_deltas() if (r["source"], r["action"], r["key"]) == (source, action, key)]
    assert rows, (source, action, key)
    return rows[0]


def test_counts_and_overview(csv_store):
    assert csv_store.count("human") == 68 and csv_store.count("agent") == 58
    ov = {r["source"]: r for r in csv_store.source_overview()}
    assert ov["agent"]["sessions"] == 5 and ov["human"]["sessions"] == 5
    assert ov["agent"]["distinct_actions"] < ov["human"]["distinct_actions"]   # lower input variety


def test_win_rates(csv_store):
    wr = {r["source"]: r for r in csv_store.win_rates()}
    assert wr["agent"]["win_rate"] == 1.0
    assert wr["human"]["win_rate"] == 0.8


def test_action_deltas_expose_seeded_defects(csv_store):
    # barracks never consume wood (should be -5)
    assert _delta(csv_store, "agent", "build_barracks", "wood")["max_delta"] == 0
    # selling wood always pays exactly +25 gold, whatever the quantity sold
    sell_gold = _delta(csv_store, "agent", "sell_wood", "gold")
    assert sell_gold["min_delta"] == sell_gold["max_delta"] == 25
    sell_wood = _delta(csv_store, "agent", "sell_wood", "wood")
    assert sell_wood["min_delta"] != sell_wood["max_delta"]


def test_transitions_reveal_trade_loop(csv_store):
    top_agent = [r for r in csv_store.action_transitions() if r["source"] == "agent"]
    assert {"sell_wood -> buy_wood", "buy_wood -> sell_wood"} <= {r["transition"] for r in top_agent[:3]}


def test_no_negative_values_in_sample(csv_store):
    assert csv_store.impossible_values() == []
