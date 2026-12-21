"""The GitHub/Jira mock serves the copied definitions exactly and follows its state rules."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from mcp import Client

from mock_servers.common import MockState
from mock_servers.github_jira import SAMPLE_DATA, build_server
from workbench.checks import changed_paths
from workbench.runner import take_snapshot

ROOT = Path(__file__).resolve().parent.parent
TOOLSET = json.loads((ROOT / "toolsets" / "github-jira.json").read_text(encoding="utf-8"))
REPO = {"owner": "northwind", "repo": "web-app"}


async def call(state, name, args):
    async with Client(build_server(state)) as client:
        result = await client.call_tool(name, args)
    text = result.content[0].text
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        value = text
    return value, bool(result.is_error)


def fresh():
    return MockState(SAMPLE_DATA)


def changes(state):
    return changed_paths(SAMPLE_DATA, state.data)


@pytest.mark.anyio
async def test_mock_serves_the_copied_definitions_exactly():
    snapshot = await take_snapshot("github-jira", SAMPLE_DATA)
    assert snapshot.id == TOOLSET["id"]
    assert len(snapshot.tools) == 22


# ---------------------------------------------------------------- GitHub


@pytest.mark.anyio
async def test_github_create_issue_gets_next_number_and_id():
    s = fresh()
    view, err = await call(
        s,
        "issue_write",
        {**REPO, "method": "create", "title": "Fix login", "labels": ["bug"], "type": "Bug"},
    )
    assert not err and view["number"] == 45 and view["id"] == 9005
    issue = s.data["github"]["repos"]["northwind/web-app"]["issues"]["45"]
    assert (
        issue["title"] == "Fix login" and issue["status"] == "Todo" and issue["labels"] == ["bug"]
    )
    assert changes(s) == ["github.repos.northwind/web-app.issues.45"]


@pytest.mark.anyio
async def test_github_comment_status_and_sub_issue():
    s = fresh()
    _, err = await call(s, "add_issue_comment", {**REPO, "issue_number": 41, "body": "On it."})
    assert not err
    issue41 = s.data["github"]["repos"]["northwind/web-app"]["issues"]["41"]
    assert issue41["comments"][-1] == {
        "id": 502,
        "user": "mcp-bot",
        "body": "On it.",
        "reactions": [],
    }
    await call(s, "update_issue_status", {**REPO, "issue_number": 41, "status": "Done"})
    # Each successful call replaces the state with an updated copy, so read it again.
    issue41 = s.data["github"]["repos"]["northwind/web-app"]["issues"]["41"]
    assert (issue41["state"], issue41["state_reason"], issue41["status"]) == (
        "closed",
        "completed",
        "Done",
    )
    # sub_issue_id is the issue id, not its number
    _, err = await call(
        s, "sub_issue_write", {**REPO, "method": "add", "issue_number": 42, "sub_issue_id": 43}
    )
    assert err
    _, err = await call(
        s, "sub_issue_write", {**REPO, "method": "add", "issue_number": 42, "sub_issue_id": 9003}
    )
    assert not err
    assert s.data["github"]["repos"]["northwind/web-app"]["issues"]["43"]["parent"] == 42


@pytest.mark.anyio
async def test_github_search_matches_words_and_qualifiers():
    s = fresh()
    found, _ = await call(s, "search_issues", {"query": "dark mode"})
    assert [i["number"] for i in found["items"]] == [42, 44]
    found, _ = await call(s, "search_issues", {"query": 'dark mode status:"Todo"'})
    assert [i["number"] for i in found["items"]] == [42]
    found, _ = await call(s, "search_issues", {"query": "checkout is:closed"})
    assert found["items"] == []


@pytest.mark.anyio
async def test_github_errors_set_is_error_and_change_nothing():
    s = fresh()
    for name, args in [
        ("issue_read", {**REPO, "issue_number": 99, "method": "get"}),
        ("issue_read", {"owner": "northwind", "repo": "nope", "issue_number": 41, "method": "get"}),
        ("issue_write", {**REPO, "method": "create"}),
        ("issue_write", {**REPO, "method": "create", "title": "x", "type": "Epic"}),
        ("add_issue_comment", {**REPO, "issue_number": 41}),
        ("update_issue_status", {**REPO, "issue_number": 41, "status": "Duplicate"}),
        ("issue_read", {**REPO, "issue_number": 41, "method": "explode"}),
    ]:
        _, err = await call(s, name, args)
        assert err, (name, args)
    assert s.data == SAMPLE_DATA and not s.internal_errors


# ---------------------------------------------------------------- Jira


@pytest.mark.anyio
async def test_jira_create_issue_gets_next_key_and_resolves_assignee():
    s = fresh()
    out, err = await call(
        s,
        "jira_create_issue",
        {
            "project_key": "OPS",
            "summary": "Renew domain",
            "issue_type": "Task",
            "assignee": "eli@northwind.example",
            "additional_fields": json.dumps({"priority": {"name": "Low"}, "labels": ["dns"]}),
        },
    )
    assert not err and out["issue"]["key"] == "OPS-9"
    issue = s.data["jira"]["issues"]["OPS-9"]
    assert (issue["assignee"], issue["priority"], issue["labels"], issue["status"]) == (
        "acc-eli",
        "Low",
        ["dns"],
        "To Do",
    )


@pytest.mark.anyio
async def test_jira_comment_transition_and_update():
    s = fresh()
    await call(s, "jira_add_comment", {"issue_key": "PAY-3", "body": "Fix deployed."})
    assert s.data["jira"]["issues"]["PAY-3"]["comments"][-1]["id"] == "10003"
    transitions, _ = await call(s, "jira_get_transitions", {"issue_key": "PAY-3"})
    assert [t["name"] for t in transitions] == ["In Progress", "In Review", "Done"]
    _, err = await call(s, "jira_transition_issue", {"issue_key": "PAY-3", "transition_id": "done"})
    assert not err and s.data["jira"]["issues"]["PAY-3"]["status"] == "Done"
    _, err = await call(
        s,
        "jira_update_issue",
        {
            "issue_key": "OPS-8",
            "fields": json.dumps({"assignee": "Amira Haddad"}),
            "transition": "In Review",
            "comment": "Handing over.",
        },
    )
    issue = s.data["jira"]["issues"]["OPS-8"]
    assert not err and issue["assignee"] == "acc-amira" and issue["status"] == "In Review"
    assert issue["comments"][-1]["body"] == "Handing over."


@pytest.mark.anyio
async def test_jira_search_supports_simple_jql():
    s = fresh()
    cases = {
        "project = OPS": ["OPS-7", "OPS-8"],
        'project = OPS AND status = "In Progress"': ["OPS-8"],
        'text ~ "refunds partial"': ["PAY-3"],
        "priority = High ORDER BY created DESC": ["OPS-7", "PAY-3"],
        "assignee = EMPTY": ["PAY-3"],
        "project in (PAY, OPS) AND issuetype = Bug": ["OPS-8", "PAY-3"],
        "assignee = ben@northwind.example OR key = PAY-3": ["OPS-8", "PAY-3"],
        # Quotes may be single or double, and text search matches other forms of a word.
        "project = PAY AND summary ~ 'partial refunds failing'": ["PAY-3"],
        "status = 'In Progress'": ["OPS-8"],
        'summary ~ "certificate rotated"': ["OPS-7"],
        'summary ~ "\\"partial captures\\""': ["PAY-3"],
        # Every word must still match.
        'summary ~ "partial refunds login"': [],
        # AND, OR and parentheses inside quotes are text, not operators.
        'summary ~ "refunds and captures"': ["PAY-3"],
        'project = PAY AND summary ~ "refunds (partial)"': ["PAY-3"],
    }
    for jql, keys in cases.items():
        out, err = await call(s, "jira_search", {"jql": jql})
        assert not err, jql
        assert [i["key"] for i in out["issues"]] == keys, jql
    _, err = await call(s, "jira_search", {"jql": "(project = OPS)"})
    assert err


@pytest.mark.anyio
async def test_jira_errors_set_is_error_and_change_nothing():
    s = fresh()
    for name, args in [
        ("jira_get_issue", {"issue_key": "OPS-99"}),
        ("jira_get_issue", {"issue_key": "ops 7"}),  # fails the key pattern
        ("jira_create_issue", {"project_key": "NOPE", "summary": "x", "issue_type": "Task"}),
        ("jira_create_issue", {"project_key": "OPS", "summary": "x", "issue_type": "Incident"}),
        ("jira_transition_issue", {"issue_key": "OPS-7", "transition_id": "Closed"}),
        ("jira_update_issue", {"issue_key": "OPS-7", "attachments": "/etc/passwd"}),
        ("jira_update_issue", {"issue_key": "OPS-7", "fields": "{not json"}),
        ("jira_add_comment", {"issue_key": "OPS-7"}),
    ]:
        _, err = await call(s, name, args)
        assert err, (name, args)
    assert s.data == SAMPLE_DATA and not s.internal_errors


@pytest.mark.anyio
async def test_a_failed_call_leaves_no_partial_change():
    s = fresh()
    # The assignee is valid, but the transition is not: nothing may be applied.
    _, err = await call(
        s,
        "jira_update_issue",
        {
            "issue_key": "OPS-7",
            "fields": json.dumps({"assignee": "Ben Okafor"}),
            "transition": "Closed",
        },
    )
    assert err and s.data == SAMPLE_DATA


def test_sample_data_is_not_mutated_by_mock_state():
    before = copy.deepcopy(SAMPLE_DATA)
    MockState(SAMPLE_DATA).data["jira"]["issues"].clear()
    assert before == SAMPLE_DATA


@pytest.mark.anyio
@pytest.mark.parametrize("argument", ["fields", "additional_fields"])
async def test_jira_labels_and_components_are_read_like_the_real_server(argument):
    # mcp-atlassian (pinned commit), jira/fields.py: labels may be a list or comma-separated
    # text; components must be a list; a value of the wrong shape is skipped.
    async def update(value):
        s = fresh()
        args = {"issue_key": "OPS-8", "fields": "{}", argument: json.dumps(value)}
        _, err = await call(s, "jira_update_issue", args)
        assert not err, value
        return s.data["jira"]["issues"]["OPS-8"]

    assert (await update({"labels": "customer-facing"}))["labels"] == ["customer-facing"]
    assert (await update({"labels": "alerts, new"}))["labels"] == ["alerts", "new"]
    assert (await update({"labels": ["a", "b"]}))["labels"] == ["a", "b"]
    assert (await update({"labels": None}))["labels"] == []
    assert (await update({"labels": {"add": "x"}}))["labels"] == ["alerts"]
    assert (await update({"components": ["api", {"name": "web"}]}))["components"] == ["api", "web"]
    assert (await update({"components": "api"}))["components"] == []
