"""The published numbers must keep following from the raw trials."""

import json
import shutil

from typer.testing import CliRunner

from workbench import reproduce as rp
from workbench.cli import app


def test_every_published_number_is_recomputed():
    lines = rp.reproduce()
    assert len(lines) == 14
    assert [line for line in lines if not line.same] == []


def test_halves_round_away_from_zero():
    values = [0.625, -0.075, -0.1746, 0.0]
    assert [rp.whole_points(v) for v in values] == [63, -8, -17, 0]


def test_a_changed_outcome_is_noticed(tmp_path):
    results = tmp_path / "results"
    shutil.copytree(rp.RESULTS, results)
    path = results / "gate2-qwen3-8b-slack-teams-added.jsonl"
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    changed = next(r for r in records if r["outcome"] == "success")
    changed["outcome"] = "wrong_tool"
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    wrong = {line.what for line in rp.reproduce(results) if not line.same}
    assert wrong == {"tasks completed", "drop (95% interval)"}


def test_the_command_fails_when_a_value_differs(monkeypatch):
    run = CliRunner()
    good = rp.Line("Study", "trials", "5", "5")
    monkeypatch.setattr("workbench.cli.reproduce_results", lambda: [good])
    assert run.invoke(app, ["reproduce"]).exit_code == 0
    monkeypatch.setattr("workbench.cli.reproduce_results", lambda: [good._replace(found="4")])
    result = run.invoke(app, ["reproduce"])
    assert result.exit_code == 1
    assert "DIFFERENT, published: 5" in result.output
