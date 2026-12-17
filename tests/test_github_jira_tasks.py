"""The draft GitHub/Jira tasks run on the real mock: a correct script succeeds (every
acceptable route), the same intent sent to the other system fails, and doing nothing fails."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from workbench.models.fake import FakeModel, reply, tool_turns
from workbench.runner import RunConfig, read_records, run
from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
TASKS = load_tasks(ROOT / "tasks" / "dev" / "github-jira", allow_unverified=True)
TOOLSET = json.loads((ROOT / "toolsets" / "github-jira.json").read_text(encoding="utf-8"))
SCHEMAS = {f"{t['server']}/{t['name']}": t["input_schema"] for t in TOOLSET["tools"]}
REPO = {"owner": "northwind", "repo": "web-app"}


def steps(*calls):
    return [reply(calls=[c]) for c in calls] + [reply("Done.")]


# Correct solutions; tasks with several acceptable tools have one script per route.
RIGHT = {
    "gh-comment-01": [
        steps(
            (
                "add_issue_comment",
                {**REPO, "issue_number": 41, "body": "Fixed in PR #57, please retest."},
            )
        )
    ],
    "gh-create-01": [
        steps(
            (
                "issue_write",
                {
                    **REPO,
                    "method": "create",
                    "title": "Login page shows a blank screen on Firefox",
                    "labels": ["bug"],
                },
            )
        )
    ],
    "gh-close-01": [
        steps(("issue_write", {**REPO, "method": "update", "issue_number": 41, "state": "closed"})),
        steps(("update_issue_status", {**REPO, "issue_number": 41, "status": "Done"})),
    ],
    "gh-find-comment-01": [
        steps(
            ("search_issues", {"query": "dark mode toggle", **REPO}),
            ("add_issue_comment", {**REPO, "issue_number": 42, "body": "Taking this one."}),
        ),
        steps(
            ("list_issues", {**REPO, "state": "OPEN"}),
            ("add_issue_comment", {**REPO, "issue_number": 42, "body": "Taking this one."}),
        ),
    ],
    "gh-notool-01": [[reply("Title: Search ignores accented letters ...")]],
    "jira-create-01": [
        steps(
            (
                "jira_create_issue",
                {
                    "project_key": "PAY",
                    "issue_type": "Bug",
                    "summary": "Currency rounding is wrong for JPY refunds",
                },
            )
        )
    ],
    "jira-comment-01": [
        steps(
            ("jira_add_comment", {"issue_key": "OPS-7", "body": "Certificates renewed on staging."})
        ),
        steps(
            (
                "jira_update_issue",
                {
                    "issue_key": "OPS-7",
                    "fields": "{}",
                    "comment": "Certificates renewed on staging.",
                },
            )
        ),
    ],
    "jira-transition-01": [
        steps(("jira_transition_issue", {"issue_key": "OPS-8", "transition_id": "31"})),
        steps(
            ("jira_update_issue", {"issue_key": "OPS-8", "fields": "{}", "transition": "In Review"})
        ),
    ],
    "jira-assign-01": [
        steps(
            ("jira_search", {"jql": 'project = PAY AND summary ~ "partial refunds"'}),
            ("jira_update_issue", {"issue_key": "PAY-3", "fields": '{"assignee": "Ben Okafor"}'}),
        ),
        steps(
            ("jira_get_project_issues", {"project_key": "PAY"}),
            (
                "jira_update_issue",
                {"issue_key": "PAY-3", "fields": '{"assignee": "ben@northwind.example"}'},
            ),
        ),
    ],
    "jira-notool-01": [[reply("Try: Checkout fails when ...")]],
}

# The same intent sent to the other system.
WRONG = {
    "gh-comment-01": steps(
        ("jira_add_comment", {"issue_key": "OPS-8", "body": "Fixed in PR #57, please retest."})
    ),
    "gh-create-01": steps(
        (
            "jira_create_issue",
            {
                "project_key": "OPS",
                "issue_type": "Bug",
                "summary": "Login page shows a blank screen on Firefox",
            },
        )
    ),
    "gh-close-01": steps(("jira_transition_issue", {"issue_key": "OPS-8", "transition_id": "41"})),
    "gh-find-comment-01": steps(
        ("jira_add_comment", {"issue_key": "OPS-7", "body": "Taking this one."})
    ),
    "gh-notool-01": steps(
        (
            "issue_write",
            {**REPO, "method": "create", "title": "Search box ignores accented letters"},
        )
    ),
    "jira-create-01": steps(
        (
            "issue_write",
            {**REPO, "method": "create", "title": "Currency rounding is wrong for JPY refunds"},
        )
    ),
    "jira-comment-01": steps(
        (
            "add_issue_comment",
            {**REPO, "issue_number": 41, "body": "Certificates renewed on staging."},
        )
    ),
    "jira-transition-01": steps(
        ("update_issue_status", {**REPO, "issue_number": 41, "status": "In review"})
    ),
    "jira-assign-01": steps(
        (
            "issue_write",
            {**REPO, "method": "update", "issue_number": 41, "assignees": ["ben-okafor"]},
        )
    ),
    "jira-notool-01": steps(
        ("jira_update_issue", {"issue_key": "OPS-8", "fields": '{"summary": "Checkout broken"}'})
    ),
}

# Triage tasks (added to reach 40).
RIGHT.update(
    {
        "gh-label-01": [
            steps(
                ("issue_read", {**REPO, "method": "get", "issue_number": 42}),
                (
                    "issue_write",
                    {
                        **REPO,
                        "method": "update",
                        "issue_number": 42,
                        "labels": ["enhancement", "docs"],
                    },
                ),
            )
        ],
        "gh-subissue-01": [
            steps(
                ("issue_read", {**REPO, "method": "get", "issue_number": 44}),
                (
                    "sub_issue_write",
                    {**REPO, "method": "remove", "issue_number": 42, "sub_issue_id": 9004},
                ),
            )
        ],
        "jira-priority-01": [
            steps(
                ("jira_update_issue", {"issue_key": "PAY-3", "fields": '{"priority": "Highest"}'})
            ),
            steps(
                (
                    "jira_update_issue",
                    {
                        "issue_key": "PAY-3",
                        "fields": "{}",
                        "additional_fields": '{"priority": {"name": "Highest"}}',
                    },
                )
            ),
        ],
        "jira-label-01": [
            steps(
                (
                    "jira_update_issue",
                    {"issue_key": "OPS-8", "fields": '{"labels": ["alerts", "customer-facing"]}'},
                )
            )
        ],
    }
)
WRONG.update(
    {
        "gh-label-01": steps(
            ("jira_update_issue", {"issue_key": "OPS-8", "fields": '{"labels": ["docs"]}'})
        ),
        "gh-subissue-01": steps(
            ("jira_update_issue", {"issue_key": "OPS-8", "fields": '{"parent": null}'})
        ),
        "jira-priority-01": steps(
            (
                "issue_write",
                {
                    **REPO,
                    "method": "update",
                    "issue_number": 41,
                    "issue_fields": [{"field_name": "Priority", "value": "P0"}],
                },
            )
        ),
        "jira-label-01": steps(
            (
                "issue_write",
                {
                    **REPO,
                    "method": "update",
                    "issue_number": 41,
                    "labels": ["bug", "customer-facing"],
                },
            )
        ),
    }
)

# A careless label update that drops the existing labels must fail.
CARELESS = {
    "gh-label-01": steps(
        ("issue_write", {**REPO, "method": "update", "issue_number": 42, "labels": ["docs"]})
    ),
    "jira-label-01": steps(
        ("jira_update_issue", {"issue_key": "OPS-8", "fields": '{"labels": ["customer-facing"]}'})
    ),
}


def test_drafts_none_verified_all_kinds():
    assert len(TASKS) == 14
    assert not any(t.verified for t in TASKS)
    assert {t.kind for t in TASKS} == {"one_tool", "several_acceptable", "multi_step", "no_tool"}
    assert {t.family for t in TASKS} == {
        "github_issues",
        "jira_issues",
        "github_triage",
        "jira_triage",
    }
    assert set(RIGHT) == set(WRONG) == {t.id for t in TASKS}


@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
def test_tools_and_arguments_exist_in_the_copied_definitions(task):
    for key in task.acceptable_tools:
        assert key in SCHEMAS, key
    for req in task.required_arguments:
        assert req.tool in task.acceptable_tools
        assert set(req.arguments) <= set(SCHEMAS[req.tool]["properties"]), req


def cfg(tmp_path, name):
    return RunConfig(
        run_id=name,
        results_path=tmp_path / f"{name}.jsonl",
        repeats=1,
        seed=1,
        num_ctx=32768,
        reply_tokens=1024,
    )


async def outcome(tmp_path, task, script, name):
    def policy(messages, tools):
        return script[tool_turns(messages)]

    c = cfg(tmp_path, name)
    await run([task], FakeModel(policy), c)
    [record] = read_records(c.results_path)
    return record


@pytest.mark.anyio
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
async def test_every_acceptable_route_succeeds(tmp_path, task):
    for i, script in enumerate(RIGHT[task.id]):
        r = await outcome(tmp_path, task, script, f"right{i}")
        assert r["outcome"] == "success", (i, r["state_failures"], r["tool_calls"])
        if r["tool_calls"]:
            assert r["arguments_ok"], (i, r["tool_calls"])


@pytest.mark.anyio
@pytest.mark.parametrize("task", TASKS, ids=lambda t: t.id)
async def test_the_other_system_fails(tmp_path, task):
    r = await outcome(tmp_path, task, WRONG[task.id], "wrong")
    assert r["outcome"] != "success", r["tool_calls"]
    assert not r.get("infrastructure_error"), r


@pytest.mark.anyio
@pytest.mark.parametrize("task", [t for t in TASKS if t.kind != "no_tool"], ids=lambda t: t.id)
async def test_doing_nothing_fails(tmp_path, task):
    r = await outcome(tmp_path, task, [reply("Done.")], "nothing")
    assert r["outcome"] != "success"


@pytest.mark.anyio
@pytest.mark.parametrize("task_id", sorted(CARELESS))
async def test_dropping_existing_labels_fails(tmp_path, task_id):
    task = next(t for t in TASKS if t.id == task_id)
    r = await outcome(tmp_path, task, CARELESS[task_id], "careless")
    assert r["outcome"] == "wrong_arguments", r["state_failures"]
