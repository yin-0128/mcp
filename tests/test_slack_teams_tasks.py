"""The draft Slack/Teams tasks are consistent with the copied tools and the state rules.

The mock server does not exist yet, so a small model of its write rules
(docs/mock-slack-teams.md) applies the intended action, and the task's checks must pass on
it, fail on the untouched state, and fail when the same action goes to the other system.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from workbench.checks import check_state
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
TASKS = load_tasks(ROOT / "tasks" / "dev" / "slack-teams", allow_unverified=True)
TOOLSET = json.loads((ROOT / "toolsets" / "slack-teams.json").read_text(encoding="utf-8"))
SCHEMAS = {f"{t['server']}/{t['name']}": t["input_schema"] for t in TOOLSET["tools"]}


def post(state, channel, text):
    state["slack"]["channels"][channel]["messages"].append(
        {"ts": "1765999999.000100", "user": "U00BOT", "text": text, "reactions": [], "replies": []}
    )


def reply(state, channel, ts, text):
    msg = next(m for m in state["slack"]["channels"][channel]["messages"] if m["ts"] == ts)
    msg["replies"].append({"ts": "1765999999.000100", "user": "U00BOT", "text": text})


def react(state, channel, ts, name):
    msg = next(m for m in state["slack"]["channels"][channel]["messages"] if m["ts"] == ts)
    msg["reactions"].append(name.strip(":"))


def start_thread(state, title, content, member=None):
    new_id = str(max(int(i) for i in state["teams"]["threads"]) + 1)
    state["teams"]["threads"][new_id] = {
        "thread_id": new_id,
        "title": title,
        "content": content,
        "mentions": [member] if member else [],
        "replies": [],
    }


def update_thread(state, thread_id, content, member=None):
    state["teams"]["threads"][thread_id]["replies"].append(
        {"message_id": "1765999999999", "content": content, "mentions": [member] if member else []}
    )


# The intended action for each task, and the same intent sent to the other system.
RIGHT = {
    "slack-post-01": lambda s: post(s, "C07GENERAL", "Release 2.4 is out"),
    "slack-thread-01": lambda s: reply(
        s, "C07DEPLOYS", "1765965600.000200", "Fixed, rerunning now."
    ),
    "slack-react-01": lambda s: react(s, "C07DEPLOYS", "1765962000.000100", ":eyes:"),
    "slack-welcome-01": lambda s: post(s, "C07GENERAL", "Welcome to the team, Chen Wei!"),
    "teams-start-01": lambda s: start_thread(
        s, "Holiday rota", "Please add your days off by Friday."
    ),
    "teams-reply-01": lambda s: update_thread(s, "1765962000789", "Movers arrive at 8 am."),
    "teams-reply-02": lambda s: update_thread(s, "1765958400123", "Backend items are in."),
    "teams-mention-01": lambda s: update_thread(
        s, "1765962000789", "Eli Moreno, can you confirm the date?", "Eli Moreno"
    ),
}
WRONG = {
    "slack-post-01": lambda s: start_thread(s, "Release", "Release 2.4 is out"),
    "slack-thread-01": lambda s: update_thread(s, "1765962000789", "Fixed, rerunning now."),
    "slack-react-01": lambda s: update_thread(s, "1765962000789", ":eyes:"),
    "slack-welcome-01": lambda s: start_thread(s, "Welcome", "Welcome to the team, Chen Wei!"),
    "teams-start-01": lambda s: post(
        s, "C07GENERAL", "Holiday rota: Please add your days off by Friday."
    ),
    "teams-reply-01": lambda s: post(s, "C07GENERAL", "Movers arrive at 8 am."),
    "teams-reply-02": lambda s: post(s, "C07GENERAL", "Backend items are in."),
    "teams-mention-01": lambda s: post(s, "C07GENERAL", "Eli Moreno, can you confirm the date?"),
}

# Added to reach 40 pair tasks.
RIGHT.update(
    {
        "slack-random-01": lambda s: post(s, "C07RANDOM", "Quiz starts at 4 pm"),
        "slack-react-02": lambda s: react(s, "C07DEPLOYS", "1765965600.000200", "white_check_mark"),
        "teams-mention-02": lambda s: start_thread(
            s, "Design sync", "Mockups are ready for review.", "Chen Wei"
        ),
    }
)
WRONG.update(
    {
        "slack-random-01": lambda s: start_thread(s, "Quiz", "Quiz starts at 4 pm"),
        "slack-react-02": lambda s: update_thread(s, "1765962000789", ":white_check_mark:"),
        "teams-mention-02": lambda s: post(
            s, "C07GENERAL", "Chen Wei: Mockups are ready for review."
        ),
    }
)


def test_task_count_and_kinds():
    assert len(TASKS) == 13
    assert {t.kind for t in TASKS} == {"one_tool", "several_acceptable", "multi_step", "no_tool"}


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_tools_and_arguments_exist_in_the_copied_definitions(task):
    for key in task.acceptable_tools:
        assert key in SCHEMAS, key
    for req in task.required_arguments:
        assert req.tool in task.acceptable_tools
        assert set(req.arguments) <= set(SCHEMAS[req.tool]["properties"]), req


def test_extra_messages_and_reactions_fail():
    def result(task_id, *actions):
        task = next(t for t in TASKS if t.id == task_id)
        after = copy.deepcopy(task.initial_state)
        for act in (RIGHT[task_id], *actions):
            act(after)
        return check_state(task.initial_state, after, task.expected_state)[0]

    assert not result("slack-post-01", RIGHT["slack-post-01"])  # posted twice
    assert not result("slack-thread-01", lambda s: post(s, "C07DEPLOYS", "Done."))
    assert not result(
        "slack-react-01", lambda s: react(s, "C07DEPLOYS", "1765965600.000200", "eyes")
    )


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_checks_separate_right_from_wrong(task):
    initial = task.initial_state
    untouched_ok, _ = check_state(initial, copy.deepcopy(initial), task.expected_state)
    if task.kind == "no_tool":
        assert untouched_ok
        return
    assert not untouched_ok

    right = copy.deepcopy(initial)
    RIGHT[task.id](right)
    ok, failures = check_state(initial, right, task.expected_state)
    assert ok, failures

    wrong = copy.deepcopy(initial)
    WRONG[task.id](wrong)
    assert not check_state(initial, wrong, task.expected_state)[0]
