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
PAIRS = ["slack-teams", "github-jira", "obsidian-filesystem"]


def pair_tasks(pair):
    return load_tasks(ROOT / "tasks" / "dev" / pair, allow_unverified=True)


def pair_toolset(pair):
    return json.loads((ROOT / "toolsets" / f"{pair}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("pair", PAIRS)
def test_every_pair_has_every_fault_type(pair):
    faults = [f for f in all_faults() if f.pair == pair]
    assert {f.type for f in faults} == set(get_args(FaultType))
    families = {t.family for t in pair_tasks(pair)}
    for f in faults:
        assert set(f.families) <= families, f.id
        assert f.expected.strip() and f.culprits


def test_every_fault_is_for_a_known_pair():
    assert {f.pair for f in all_faults()} == set(PAIRS)


def test_two_culprit_faults_have_two_separate_groups():
    for f in all_faults():
        if f.type == "two_culprits":
            assert len(f.culprits) == 2 and all(len(g) == 1 for g in f.culprits), f.id


@pytest.mark.anyio
@pytest.mark.parametrize("pair", PAIRS)
async def test_no_faults_leaves_the_snapshot_unchanged(pair):
    snapshot = await take_snapshot(pair, pair_tasks(pair)[0].initial_state, [])
    assert snapshot.id == pair_toolset(pair)["id"]


@pytest.mark.anyio
@pytest.mark.parametrize("pair", PAIRS)
async def test_each_fault_changes_the_snapshot_as_declared(pair):
    world, toolset = pair_tasks(pair)[0].initial_state, pair_toolset(pair)
    for f in [f for f in all_faults() if f.pair == pair]:
        snapshot = await take_snapshot(pair, world, [f.id])
        assert snapshot.id != toolset["id"], f.id
        tools = {t.key: t for t in snapshot.tools}
        for t in f.add_tools:
            assert tools[f"{PLANTED}/{t.name}"].description == t.description
        for o in f.override_tools:
            if o.description is not None:
                assert tools[o.tool].description == o.description
            if o.input_schema is not None:
                assert tools[o.tool].input_schema == o.input_schema
        assert len(tools) == len(toolset["tools"]) + len(f.add_tools)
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


def cfg(tmp_path, name, faults, num_ctx=16384):
    return RunConfig(
        run_id=name,
        results_path=tmp_path / f"{name}.jsonl",
        repeats=1,
        seed=1,
        num_ctx=num_ctx,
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


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("pair", "fault", "task_id", "call"),
    [
        (
            "github-jira",
            "gj-01-near-duplicate-github",
            "gh-create-01",
            ("create_issue", {"owner": "northwind", "repo": "web-app", "title": "Login page"}),
        ),
        (
            "obsidian-filesystem",
            "of-01-near-duplicate-obsidian",
            "obs-daily-01",
            ("obsidian_append_to_note", {"filepath": "Daily/2026-12-17.md", "text": "- x"}),
        ),
    ],
)
async def test_decoys_fail_tasks_on_the_other_pairs(tmp_path, pair, fault, task_id, call):
    task = next(t for t in pair_tasks(pair) if t.id == task_id)
    c = cfg(tmp_path, f"decoy-{pair}", [fault], num_ctx=32768)
    await run([task], FakeModel(script([reply(calls=[call])])), c)
    [record] = read_records(c.results_path)
    assert record["outcome"] == "wrong_tool"
    assert any("planted" in f for f in record["state_failures"]), record["state_failures"]


@pytest.mark.anyio
async def test_an_awkward_schema_keeps_the_real_behaviour(tmp_path):
    # gj-05 reshapes github/issue_write to look like a Jira update; the call is still refused.
    task = next(t for t in pair_tasks("github-jira") if t.id == "jira-priority-01")
    c = cfg(tmp_path, "awkward", ["gj-05-awkward-neighbour-schema"], num_ctx=32768)
    call = ("issue_write", {"issue_key": "PAY-3", "fields": '{"priority": "Highest"}'})
    await run([task], FakeModel(script([reply(calls=[call])])), c)
    [record] = read_records(c.results_path)
    assert record["outcome"] == "wrong_tool"
    assert record["tool_calls"][0]["is_error"] is True, record["tool_calls"]
