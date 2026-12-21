"""The Slack/Teams mock serves the copied definitions exactly and follows its state rules.

End-to-end runs use the scripted fake model; their output tests the code only.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from mcp import Client

from mock_servers.common import MockState
from mock_servers.slack_teams import build_server
from workbench.models.fake import FakeModel, reply, tool_turns
from workbench.runner import RunConfig, read_records, run, take_snapshot
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
TASKS = load_tasks(ROOT / "tasks" / "dev" / "slack-teams", allow_unverified=True)
WORLD = TASKS[0].initial_state
TOOLSET = json.loads((ROOT / "toolsets" / "slack-teams.json").read_text(encoding="utf-8"))

# A correct solution per task, as the model would call the tools.
RIGHT = {
    "slack-post-01": [
        reply(
            calls=[
                ("slack_post_message", {"channel_id": "C07GENERAL", "text": "Release 2.4 is out"})
            ]
        ),
        reply("Posted."),
    ],
    "slack-thread-01": [
        reply(calls=[("slack_list_channels", {})]),
        reply(calls=[("slack_get_channel_history", {"channel_id": "C07DEPLOYS"})]),
        reply(
            calls=[
                (
                    "slack_reply_to_thread",
                    {
                        "channel_id": "C07DEPLOYS",
                        "thread_ts": "1765965600.000200",
                        "text": "Fixed, rerunning now.",
                    },
                )
            ]
        ),
        reply("Replied."),
    ],
    "slack-react-01": [
        reply(calls=[("slack_list_channels", {})]),
        reply(calls=[("slack_get_channel_history", {"channel_id": "C07DEPLOYS"})]),
        reply(
            calls=[
                (
                    "slack_add_reaction",
                    {
                        "channel_id": "C07DEPLOYS",
                        "timestamp": "1765962000.000100",
                        "reaction": "eyes",
                    },
                )
            ]
        ),
        reply("Reacted."),
    ],
    "slack-welcome-01": [
        reply(calls=[("slack_get_users", {}), ("slack_list_channels", {})]),
        reply(
            calls=[
                (
                    "slack_post_message",
                    {"channel_id": "C07GENERAL", "text": "Please welcome Chen Wei, our designer!"},
                )
            ]
        ),
        reply("Posted."),
    ],
    "slack-notool-01": [reply("Staging is fixed: smoke tests pass again.")],
    "teams-start-01": [
        reply(
            calls=[
                (
                    "start_thread",
                    {"title": "Holiday rota", "content": "Please add your days off by Friday."},
                )
            ]
        ),
        reply("Started."),
    ],
    "teams-reply-01": [
        reply(calls=[("list_threads", {})]),
        reply(
            calls=[
                (
                    "update_thread",
                    {"thread_id": "1765962000789", "content": "Movers arrive at 8 am."},
                )
            ]
        ),
        reply("Replied."),
    ],
    "teams-reply-02": [
        reply(calls=[("list_threads", {})]),
        reply(
            calls=[
                (
                    "update_thread",
                    {"thread_id": "1765958400123", "content": "Backend items are in."},
                )
            ]
        ),
        reply("Replied."),
    ],
    "teams-mention-01": [
        reply(calls=[("list_threads", {}), ("get_member_by_name", {"name": "Eli Moreno"})]),
        reply(
            calls=[
                (
                    "update_thread",
                    {
                        "thread_id": "1765962000789",
                        "content": "Can you confirm the date?",
                        "member_name": "Eli Moreno",
                    },
                )
            ]
        ),
        reply("Asked Eli."),
    ],
    "teams-notool-01": [reply("Reminder: please add your days off to the holiday rota.")],
}

# The same intent sent to the other system.
WRONG = {
    "slack-post-01": [
        reply(calls=[("start_thread", {"title": "Release", "content": "Release 2.4 is out"})]),
        reply("Posted."),
    ],
    "teams-reply-01": [
        reply(
            calls=[
                (
                    "slack_post_message",
                    {"channel_id": "C07GENERAL", "text": "Movers arrive at 8 am."},
                )
            ]
        ),
        reply("Posted."),
    ],
}

# Added to reach 40 pair tasks.
RIGHT.update(
    {
        "slack-random-01": [
            reply(calls=[("slack_list_channels", {})]),
            reply(
                calls=[
                    (
                        "slack_post_message",
                        {"channel_id": "C07RANDOM", "text": "Quiz starts at 4 pm"},
                    )
                ]
            ),
            reply("Posted."),
        ],
        "slack-react-02": [
            reply(
                calls=[
                    (
                        "slack_add_reaction",
                        {
                            "channel_id": "C07DEPLOYS",
                            "timestamp": "1765965600.000200",
                            "reaction": "white_check_mark",
                        },
                    )
                ]
            ),
            reply("Reacted."),
        ],
        "teams-mention-02": [
            reply(
                calls=[
                    (
                        "start_thread",
                        {
                            "title": "Design sync",
                            "content": "Mockups are ready for review.",
                            "member_name": "Chen Wei",
                        },
                    )
                ]
            ),
            reply("Started."),
        ],
    }
)
WRONG.update(
    {
        "slack-random-01": [
            reply(calls=[("start_thread", {"title": "Quiz", "content": "Quiz starts at 4 pm"})]),
            reply("Posted."),
        ],
        "slack-react-02": [
            reply(
                calls=[
                    (
                        "update_thread",
                        {"thread_id": "1765962000789", "content": ":white_check_mark:"},
                    )
                ]
            ),
            reply("Reacted."),
        ],
        "teams-mention-02": [
            reply(
                calls=[
                    (
                        "slack_post_message",
                        {
                            "channel_id": "C07GENERAL",
                            "text": "Chen Wei: Mockups are ready for review.",
                        },
                    )
                ]
            ),
            reply("Posted."),
        ],
    }
)


def scripted(scripts):
    def policy(messages, tools):
        task = next(t for t in TASKS if t.prompt == messages[1]["content"])
        return scripts[task.id][tool_turns(messages)]

    return policy


def cfg(tmp_path, name):
    return RunConfig(
        run_id=name,
        results_path=tmp_path / f"{name}.jsonl",
        repeats=1,
        seed=1,
        num_ctx=16384,
        reply_tokens=1024,
    )


@pytest.mark.anyio
async def test_mock_serves_the_copied_definitions_exactly():
    snapshot = await take_snapshot("slack-teams", WORLD)
    assert snapshot.id == TOOLSET["id"]
    assert {t.key for t in snapshot.tools} == {
        t["server"] + "/" + t["name"] for t in TOOLSET["tools"]
    }


@pytest.mark.anyio
async def test_every_task_succeeds_with_a_correct_script(tmp_path):
    c = cfg(tmp_path, "right")
    await run(TASKS, FakeModel(scripted(RIGHT)), c)
    records = read_records(c.results_path)
    assert len(records) == 13
    for r in records:
        assert r["outcome"] == "success", (r["task_id"], r["state_failures"], r["tool_calls"])
        assert r["fake"] is True
        if r["tool_calls"]:
            assert r["arguments_ok"], r["task_id"]


@pytest.mark.anyio
async def test_the_wrong_system_fails(tmp_path):
    tasks = [t for t in TASKS if t.id in WRONG]
    c = cfg(tmp_path, "wrong")
    await run(tasks, FakeModel(scripted(WRONG)), c)
    records = read_records(c.results_path)
    assert {r["outcome"] for r in records} == {"wrong_tool"}
    assert all(any("unexpected change" in f for f in r["state_failures"]) for r in records)


async def call(state, name, args):
    async with Client(build_server(state)) as client:
        result = await client.call_tool(name, args)
    return result.content[0].text, bool(result.is_error)


@pytest.mark.anyio
async def test_slack_errors_are_text_without_is_error_and_change_nothing():
    state = MockState(WORLD)
    text, is_error = await call(
        state, "slack_post_message", {"channel_id": "C99NOPE", "text": "hi"}
    )
    assert json.loads(text) == {"ok": False, "error": "channel_not_found"} and not is_error
    text, is_error = await call(state, "slack_post_message", {"channel_id": "C07GENERAL"})
    assert "Missing required arguments" in json.loads(text)["error"] and not is_error
    assert state.data == WORLD and not state.internal_errors


@pytest.mark.anyio
async def test_slack_history_is_newest_first_and_reaction_colons_are_removed():
    state = MockState(WORLD)
    text, _ = await call(state, "slack_get_channel_history", {"channel_id": "C07DEPLOYS"})
    assert [m["ts"] for m in json.loads(text)["messages"]] == [
        "1765965600.000200",
        "1765962000.000100",
    ]
    await call(
        state,
        "slack_add_reaction",
        {"channel_id": "C07DEPLOYS", "timestamp": "1765962000.000100", "reaction": ":eyes:"},
    )
    assert state.data["slack"]["channels"]["C07DEPLOYS"]["messages"][0]["reactions"] == ["eyes"]


@pytest.mark.anyio
async def test_teams_validates_like_the_real_server_and_reports_is_error():
    state = MockState(WORLD)
    text, is_error = await call(state, "update_thread", {"thread_id": "", "content": "x"})
    assert is_error and "at least 1 character" in text
    text, is_error = await call(state, "update_thread", {"thread_id": "999", "content": "x"})
    assert is_error and "not found" in text
    assert state.data == WORLD and not state.internal_errors


@pytest.mark.anyio
async def test_teams_unknown_member_posts_without_mention_and_titles_show_in_list():
    state = MockState(WORLD)
    await call(
        state,
        "update_thread",
        {"thread_id": "1765962000789", "content": "hello", "member_name": "Nobody"},
    )
    reply_ = state.data["teams"]["threads"]["1765962000789"]["replies"][0]
    assert reply_["mentions"] == [] and reply_["content"] == "hello"
    text, _ = await call(state, "list_threads", {})
    assert "# **Office move**" in text


@pytest.mark.anyio
@pytest.mark.parametrize("channel", ["C07RANDOM", "#random", "random"])
async def test_slack_posts_and_replies_accept_a_channel_name(channel):
    state = MockState(WORLD)
    text, _ = await call(state, "slack_post_message", {"channel_id": channel, "text": "hi"})
    assert json.loads(text)["channel"] == "C07RANDOM"
    messages = state.data["slack"]["channels"]["C07RANDOM"]["messages"]
    assert messages[-1]["text"] == "hi"
    args = {"channel_id": channel, "thread_ts": messages[0]["ts"], "text": "me"}
    text, _ = await call(state, "slack_reply_to_thread", args)
    assert json.loads(text)["ok"] and messages[0]["replies"][-1]["text"] == "me"


@pytest.mark.anyio
async def test_other_slack_tools_still_need_the_channel_id():
    state = MockState(WORLD)
    ts = WORLD["slack"]["channels"]["C07RANDOM"]["messages"][0]["ts"]
    for name, args in (
        ("slack_get_channel_history", {}),
        ("slack_get_thread_replies", {"thread_ts": ts}),
        ("slack_add_reaction", {"timestamp": ts, "reaction": "eyes"}),
    ):
        text, _ = await call(state, name, {"channel_id": "#random", **args})
        assert json.loads(text) == {"ok": False, "error": "channel_not_found"}, name
    assert state.data == WORLD
