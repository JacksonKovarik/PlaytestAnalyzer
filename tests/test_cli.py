import json

from playtestanalyzer.__main__ import main


def test_cli_analyze_writes_report_and_metrics(tmp_path, capsys):
    rc = main(["analyze", "--preset", "strategy", "--mode", "freerange", "--strategy", "hybrid",
               "--provider", "fake", "--out-dir", str(tmp_path)])
    assert rc == 0
    run = json.loads((tmp_path / "run.json").read_text())
    assert run["metrics"]["strategy"] == "hybrid" and run["metrics"]["provider"] == "fake"
    assert (tmp_path / "report.md").read_text().startswith("# Offline report")
    assert "input tokens" in capsys.readouterr().out


def test_cli_compare_lists_every_strategy(capsys):
    assert main(["compare", "--preset", "strategy"]) == 0
    out = capsys.readouterr().out
    assert all(s in out for s in ("full", "sql", "hybrid"))
