"""Base shows only the task's own app; added shows both apps of the pair."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from workbench.cli import app
from workbench.conditions import BASE_SERVER, Condition, InvalidToolset
from workbench.models.fake import FakeModel, reply
from workbench.runner import RunConfig, StopRun, read_records, run, take_snapshot
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
PAIRS = ["slack-teams", "github-jira", "obsidian-filesystem"]


def pair_tasks(pair):
    return load_tasks(ROOT / "tasks" / "dev" / pair, allow_unverified=True)


async def records(tmp_path, tasks, condition, repeats=1, faults=()):
    path = tmp_path / f"{condition}-{len(faults)}.jsonl"
    c = RunConfig(
        run_id="t",
        results_path=path,
        repeats=repeats,
        seed=1,
        num_ctx=24576,
        reply_tokens=1024,
        condition=Condition(name=condition),
        faults=list(faults),
    )
    await run(tasks, FakeModel(lambda messages, tools: reply("Done.")), c)
    return read_records(path)


@pytest.mark.anyio
@pytest.mark.parametrize("pair", PAIRS)
async def test_base_shows_exactly_the_tasks_own_server(tmp_path, pair):
    tasks = pair_tasks(pair)
    snapshot = await take_snapshot(pair, tasks[0].initial_state)
    by_id = {t.id: t for t in tasks}
    for r in await records(tmp_path, tasks, "base"):
        server = BASE_SERVER[by_id[r["task_id"]].family]
        assert r["condition"] == "base"
        assert r["visible_tools"] == sorted(t.key for t in snapshot.tools if t.server == server)
        # Everything needed for the task must still be there.
        assert set(by_id[r["task_id"]].acceptable_tools) <= set(r["visible_tools"])
    for r in await records(tmp_path, tasks, "added"):
        assert r["condition"] == "added"
        assert r["visible_tools"] == sorted(t.key for t in snapshot.tools)


@pytest.mark.anyio
async def test_both_conditions_use_the_same_seeds(tmp_path):
    tasks = pair_tasks("slack-teams")[:3]
    base = await records(tmp_path, tasks, "base", repeats=2)
    added = await records(tmp_path, tasks, "added", repeats=2)
    assert [(r["task_id"], r["seed"]) for r in base] == [(r["task_id"], r["seed"]) for r in added]
    assert base[0]["config_hash"] != added[0]["config_hash"]


@pytest.mark.anyio
@pytest.mark.parametrize("condition", ["base", "added"])
async def test_a_planted_tool_is_the_only_difference_order_included(tmp_path, condition):
    tasks = pair_tasks("slack-teams")
    decoy = "planted/slack_send_message"
    plain = await records(tmp_path, tasks, condition, repeats=3)
    fault = await records(tmp_path, tasks, condition, 3, ["st-01-near-duplicate-slack"])
    for p, f in zip(plain, fault, strict=True):
        assert decoy in f["tool_order"] and decoy not in p["tool_order"]
        assert [k for k in f["tool_order"] if k != decoy] == p["tool_order"]
    assert len({f["tool_order"].index(decoy) for f in fault}) > 3  # its place varies


@pytest.mark.anyio
@pytest.mark.parametrize("pair", PAIRS)
async def test_base_tools_keep_their_order_when_the_second_app_is_added(tmp_path, pair):
    tasks = pair_tasks(pair)
    base = await records(tmp_path, tasks, "base", repeats=3)
    added = await records(tmp_path, tasks, "added", repeats=3)
    firsts = 0
    for b, a in zip(base, added, strict=True):
        shared = set(b["tool_order"])
        assert len(a["tool_order"]) > len(shared)
        assert [k for k in a["tool_order"] if k in shared] == b["tool_order"]
        firsts += a["tool_order"][0] in shared
    assert 0 < firsts < len(added)  # the added tools are mixed in, not put at one end


@pytest.mark.anyio
async def test_base_order_is_the_one_used_in_the_recorded_runs(tmp_path):
    recorded = read_records(ROOT / "results" / "base2-qwen3-8b-24k-slack-teams.jsonl")
    want = {(r["task_id"], r["repeat"]): r["tool_order"] for r in recorded}
    now = await records(tmp_path, pair_tasks("slack-teams"), "base", repeats=5)
    assert {(r["task_id"], r["repeat"]): r["tool_order"] for r in now} == want


@pytest.mark.anyio
async def test_a_fault_on_a_hidden_tool_is_refused(tmp_path):
    slack = [t for t in pair_tasks("slack-teams") if t.family == "slack_messaging"][:1]
    faults = ["st-03-misleading-description"]  # changes a Teams tool only
    with pytest.raises(StopRun, match="does not see"):
        await records(tmp_path, slack, "base", faults=faults)
    [r] = await records(tmp_path, slack, "added", faults=faults)
    assert "teams/list_members" in r["visible_tools"]


@pytest.mark.anyio
async def test_a_family_without_a_base_server_is_refused(tmp_path):
    task = pair_tasks("slack-teams")[0].model_copy(update={"family": "unknown"})
    with pytest.raises(InvalidToolset, match="no base server"):
        await records(tmp_path, [task], "base")


def test_cli_requires_a_known_condition(tmp_path):
    args = [
        "run",
        "--model",
        "x",
        "--num-ctx",
        "24576",
        "--temperature",
        "0",
        "--seed",
        "1",
        "--tasks",
    ]
    args += [str(ROOT / "tasks/dev/slack-teams"), "--allow-unverified"]
    args += ["--results-dir", str(tmp_path)]
    assert CliRunner().invoke(app, args).exit_code == 2
    assert CliRunner().invoke(app, [*args, "--condition", "bsae"]).exit_code == 2
    assert not list(tmp_path.iterdir())


def test_cli_refuses_an_unknown_task_id(tmp_path):
    args = ["run", "--model", "x", "--num-ctx", "24576", "--temperature", "0", "--seed", "1"]
    args += ["--tasks", str(ROOT / "tasks/dev/slack-teams"), "--allow-unverified"]
    args += ["--results-dir", str(tmp_path), "--condition", "base", "--task", "slack-psot-01"]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2 and "slack-psot-01" in result.output
    assert not list(tmp_path.iterdir())
