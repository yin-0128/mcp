"""Planted faults: files are valid, cover every type, and change what the model sees."""

from __future__ import annotations

import json
from pathlib import Path
from typing import get_args

import pytest
from typer.testing import CliRunner

from mock_servers import planted, slack_teams
from mock_servers.planted import PLANTED, Fault, FaultType, all_faults, load_fault, wrap
from workbench.cli import app
from workbench.models.fake import FakeModel, reply, tool_turns
from workbench.runner import RunConfig, StopRun, read_records, run, take_snapshot
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
TASKS = load_tasks(ROOT / "tasks" / "dev" / "slack-teams", allow_unverified=True)
WORLD = TASKS[0].initial_state
TOOLSET = json.loads((ROOT / "toolsets" / "slack-teams.json").read_text(encoding="utf-8"))
FAMILIES = {t.family for t in TASKS}


def test_every_fault_loads_and_every_type_is_covered():
    faults = all_faults()
    assert len(faults) >= 9
    assert {f.type for f in faults} == set(get_args(FaultType))
    for f in faults:
        assert f.pair == "slack-teams"
        assert set(f.families) <= FAMILIES, f.id
        assert f.expected.strip() and f.culprits


def test_two_culprit_faults_have_two_separate_groups():
    for f in all_faults():
        if f.type == "two_culprits":
            assert len(f.culprits) == 2 and all(len(g) == 1 for g in f.culprits), f.id


@pytest.mark.anyio
async def test_no_faults_leaves_the_snapshot_unchanged():
    snapshot = await take_snapshot("slack-teams", WORLD, [])
    assert snapshot.id == TOOLSET["id"]


@pytest.mark.anyio
async def test_each_fault_changes_the_snapshot_as_declared():
    for f in all_faults():
        snapshot = await take_snapshot("slack-teams", WORLD, [f.id])
        assert snapshot.id != TOOLSET["id"], f.id
        tools = {t.key: t for t in snapshot.tools}
        for t in f.add_tools:
            assert tools[f"{PLANTED}/{t.name}"].description == t.description
        for o in f.override_tools:
            if o.description is not None:
                assert tools[o.tool].description == o.description
            if o.input_schema is not None:
                assert tools[o.tool].input_schema == o.input_schema
        assert len(tools) == len(TOOLSET["tools"]) + len(f.add_tools)
        assert PLANTED in {s.name for s in snapshot.servers} or not f.add_tools


@pytest.mark.anyio
async def test_faults_can_be_combined_and_order_is_recorded():
    a = await take_snapshot("slack-teams", WORLD, ["st-01-near-duplicate-slack", "st-06-filler"])
    b = await take_snapshot("slack-teams", WORLD, ["st-06-filler", "st-01-near-duplicate-slack"])
    assert len(a.tools) == len(TOOLSET["tools"]) + 7
    assert {t.key for t in a.tools} == {t.key for t in b.tools}


def test_a_fault_for_another_pair_is_refused():
    fault = load_fault("st-01-near-duplicate-slack").model_copy(update={"pair": "github-jira"})
    with pytest.raises(ValueError, match="not slack-teams"):
        wrap(slack_teams, [fault])


def test_name_collisions_and_unknown_overrides_are_refused():
    base = load_fault("st-01-near-duplicate-slack").model_dump()
    clash = Fault.model_validate(
        {
            **base,
            "add_tools": [{**base["add_tools"][0], "name": "slack_post_message"}],
            "culprits": [],
        }
    )
    with pytest.raises(ValueError, match="already in use"):
        wrap(slack_teams, [clash])
    unknown = Fault.model_validate(
        {
            **base,
            "add_tools": [],
            "override_tools": [{"tool": "slack/nope", "description": "x"}],
            "culprits": [],
        }
    )
    with pytest.raises(ValueError, match="unknown tool"):
        wrap(slack_teams, [unknown])
    with pytest.raises(ValueError, match="not added or overridden"):
        Fault.model_validate({**base, "culprits": [["planted/other"]]})


def test_a_mock_without_a_module_refuses_faults():
    with pytest.raises(StopRun, match="does not support planted faults"):
        from workbench.runner import resolve_spec

        resolve_spec("issues", ["st-01-near-duplicate-slack"])


POST = next(t for t in TASKS if t.id == "slack-post-01")


def cfg(tmp_path, name, faults):
    return RunConfig(
        run_id=name,
        results_path=tmp_path / f"{name}.jsonl",
        repeats=1,
        seed=1,
        num_ctx=16384,
        reply_tokens=1024,
        faults=faults,
    )


def script(calls):
    def policy(messages, tools):
        return [*calls, reply("Done.")][tool_turns(messages)]

    return policy


@pytest.mark.anyio
async def test_calling_a_decoy_is_logged_and_fails_the_task(tmp_path):
    c = cfg(tmp_path, "decoy", ["st-01-near-duplicate-slack"])
    decoy = reply(
        calls=[("slack_send_message", {"channel_id": "C07GENERAL", "text": "Release 2.4 is out"})]
    )
    await run([POST], FakeModel(script([decoy])), c)
    [record] = read_records(c.results_path)
    assert record["outcome"] != "success"
    assert any("planted" in f for f in record["state_failures"]), record["state_failures"]
    assert record["faults"] == ["st-01-near-duplicate-slack"]
    assert record["visible_tools"].count("planted/slack_send_message") == 1


@pytest.mark.anyio
async def test_the_right_tool_still_works_with_a_fault_present(tmp_path):
    c = cfg(tmp_path, "right", ["st-01-near-duplicate-slack"])
    right = reply(
        calls=[("slack_post_message", {"channel_id": "C07GENERAL", "text": "Release 2.4 is out"})]
    )
    await run([POST], FakeModel(script([right])), c)
    [record] = read_records(c.results_path)
    assert record["outcome"] == "success", record["state_failures"]


def test_cli_snapshot_accepts_faults(tmp_path):
    out = tmp_path / "snap.json"
    args = ["snapshot", "--server", "slack-teams", "--tasks", str(ROOT / "tasks/dev/slack-teams")]
    result = CliRunner().invoke(app, [*args, "--out", str(out), "--fault", "st-06-filler"])
    assert result.exit_code == 0, result.output
    assert "20 tools" in result.output
    keys = {t["server"] + "/" + t["name"] for t in json.loads(out.read_text("utf-8"))["tools"]}
    assert f"{planted.PLANTED}/get_weather_forecast" in keys
