import json

import pytest
from conftest import DEV_TASKS
from typer.testing import CliRunner

from workbench.budget import ToolsetTooLarge
from workbench.cli import app
from workbench.models.base import FormatError, ModelUnavailable
from workbench.models.fake import FakeModel, reply, tool_turns
from workbench.runner import RunConfig, StopRun, read_records, run
from workbench.tasks import load_tasks

SCRIPTS = {
    "file a new bug": [
        reply(
            calls=[
                ("create_issue", {"title": "Search page crashes on empty query", "labels": ["bug"]})
            ]
        ),
        reply("Done, filed as issue 4."),
    ],
    "login timing out": [
        reply(calls=[("search_issues", {"query": "login"})]),
        reply(calls=[("add_comment", {"issue_id": 1, "text": "Fixed in 2.1"})]),
        reply("Comment added."),
    ],
    "difference between": [
        reply("A bug report describes a fault; a feature request asks for something new.")
    ],
}


def solver(messages, tools):
    prompt = messages[1]["content"]
    script = next(s for key, s in SCRIPTS.items() if key in prompt)
    return script[tool_turns(messages)]


def cfg(tmp_path, **kw):
    base = dict(
        run_id="t",
        results_path=tmp_path / "r.jsonl",
        repeats=5,
        seed=1,
        num_ctx=16384,
        reply_tokens=1024,
    )
    return RunConfig(**(base | kw))


@pytest.fixture
def tasks():
    return load_tasks(DEV_TASKS, allow_unverified=True)


@pytest.mark.anyio
async def test_three_tasks_five_repeats_give_fifteen_valid_records(tmp_path, tasks):
    c = cfg(tmp_path)
    await run(tasks, FakeModel(solver), c)
    records = read_records(c.results_path)
    assert len(records) == 15
    assert all(r["outcome"] == "success" and r["final_state_ok"] for r in records)
    assert all(r["fake"] is True and r["model"] == "fake:scripted" for r in records)
    assert all(r["raw_response"] and r["toolset_id"] and r["tool_order"] for r in records)
    assert len({r["trial_id"] for r in records}) == 15
    assert {r["step_limit"] for r in records} == {c.step_limit}
    comment = next(r for r in records if r["task_id"] == "issues-comment-01")
    assert [c["tool"] for c in comment["tool_calls"]] == [
        "issues/search_issues",
        "issues/add_comment",
    ]
    assert comment["arguments_ok"]


@pytest.mark.anyio
async def test_tool_order_is_seeded_and_varies_across_repeats(tmp_path, tasks):
    c = cfg(tmp_path)
    await run(tasks, FakeModel(solver), c)
    again = cfg(tmp_path, results_path=tmp_path / "again.jsonl")
    await run(tasks, FakeModel(solver), again)
    first, second = read_records(c.results_path), read_records(again.results_path)
    assert [r["tool_order"] for r in first] == [r["tool_order"] for r in second]
    assert len({tuple(r["tool_order"]) for r in first}) > 1


class Interrupted(Exception):
    pass


@pytest.mark.anyio
async def test_stop_and_resume_neither_repeats_nor_loses(tmp_path, tasks):
    c = cfg(tmp_path)

    def stop_after_seven(record):
        if len(read_records(c.results_path)) == 7:
            raise Interrupted

    with pytest.raises(Interrupted):
        await run(tasks, FakeModel(solver), c, on_record=stop_after_seven)
    # A crash in the middle of writing leaves a partial line; it must be skipped, not kept.
    with c.results_path.open("a", encoding="utf-8") as f:
        f.write('{"run_id": "t", "task_')

    model = FakeModel(solver)
    await run(tasks, model, c)
    records = read_records(c.results_path)
    keys = [(r["task_id"], r["repeat"]) for r in records]
    assert len(records) == 15 and len(set(keys)) == 15
    assert model.calls > 0


@pytest.mark.anyio
async def test_infrastructure_errors_are_recorded_and_retried(tmp_path, tasks):
    failed = set()

    def flaky(messages, tools):
        key = messages[1]["content"]
        if key not in failed:
            failed.add(key)
            raise ModelUnavailable("connection refused")
        return solver(messages, tools)

    c = cfg(tmp_path, repeats=1)
    await run(tasks, FakeModel(flaky), c)
    records = read_records(c.results_path)
    assert [r["outcome"] for r in records].count("infrastructure_error") == 3
    assert [r["outcome"] for r in records].count("success") == 3
    assert {r["attempt"] for r in records if r["outcome"] == "success"} == {2}


@pytest.mark.anyio
async def test_summary_names_trials_given_up_after_infrastructure_errors(tmp_path, tasks):
    def broken(messages, tools):
        if "file a new bug" in messages[1]["content"]:
            raise ModelUnavailable("connection refused")
        return solver(messages, tools)

    c = cfg(tmp_path, repeats=1)
    await run(tasks, FakeModel(broken), c)
    out = CliRunner().invoke(app, ["summary", str(c.results_path)]).output
    assert "1 trial(s) have only infrastructure errors" in out and "issues-create-01" in out


@pytest.mark.anyio
async def test_format_errors_and_wrong_tools_are_model_failures(tmp_path, tasks):
    def bad(messages, tools):
        if "file a new bug" in messages[1]["content"]:
            raise FormatError("not json", raw="<garbage>")
        if "login" in messages[1]["content"] and tool_turns(messages) == 0:
            return reply(calls=[("create_issue", {"title": "Fixed in 2.1"})])
        return reply("ok")

    c = cfg(tmp_path, repeats=1)
    await run(tasks, FakeModel(bad), c)
    outcomes = {r["task_id"]: r for r in read_records(c.results_path)}
    assert outcomes["issues-create-01"]["outcome"] == "format_error"
    assert outcomes["issues-create-01"]["raw_response"] == ["<garbage>"]
    assert outcomes["issues-comment-01"]["outcome"] == "wrong_tool"
    assert "unexpected change at next_id" in outcomes["issues-comment-01"]["state_failures"]


@pytest.mark.anyio
async def test_endless_tool_calls_hit_the_step_limit(tmp_path, tasks):
    def loop(messages, tools):
        return reply(calls=[("search_issues", {"query": "login"})])

    c = cfg(tmp_path, repeats=1, step_limit=3)
    await run([t for t in tasks if t.kind == "multi_step"], FakeModel(loop), c)
    (record,) = read_records(c.results_path)
    assert record["outcome"] == "step_limit" and len(record["tool_calls"]) == 3


@pytest.mark.anyio
async def test_oversized_toolset_is_refused_before_any_model_call(tmp_path, tasks):
    model = FakeModel(solver)
    with pytest.raises(ToolsetTooLarge, match="does not fit"):
        await run(tasks, model, cfg(tmp_path, num_ctx=2000))
    assert model.calls == 0
    assert not (tmp_path / "r.jsonl").exists()


@pytest.mark.anyio
async def test_resuming_with_a_different_configuration_is_refused(tmp_path, tasks):
    c = cfg(tmp_path, repeats=1)
    await run(tasks, FakeModel(solver), c)
    with pytest.raises(StopRun, match="different configuration"):
        await run(tasks, FakeModel(solver), cfg(tmp_path, repeats=1, seed=2))


def test_records_are_json_lines(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text(json.dumps({"a": 1}) + "\n", encoding="utf-8")
    assert read_records(p) == [{"a": 1}]
