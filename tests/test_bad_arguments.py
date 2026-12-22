"""A model's malformed arguments must give an ordinary tool error, never crash a mock.

A crash is recorded as an infrastructure error: the trial is rerun, then dropped, and the
model's mistake disappears from the results.
"""

from __future__ import annotations

import copy
import json
import random

import pytest

from mock_servers import github_jira, obsidian_filesystem, slack_teams
from mock_servers.common import MockState

WORLDS = {
    slack_teams: "slack-teams/slack-post-01",
    github_jira: "github-jira/gh-close-01",
    obsidian_filesystem: "obsidian-filesystem/obs-find-01",
}
BAD = [None, True, 0, -1, 7, 1.5, "", "ten", "PAY", "PAY-3", "Daily", "/workspace", "{", "[]"]
BAD += [[], [None], [1], ["x"], [["x"]], [{}], [{"name": "x"}], [{"key": None}], {}, {"x": 1}]
BAD += [{"name": None}, {"var": "path"}, {">": [{"var": "frontmatter.status"}, 3]}]
BAD += [{"==": [1]}, {"regexp": ["*x", "a"]}, {"in": [1, 2]}, {"glob": []}, {"!": []}]
BAD += [json.dumps({k: v}) for k in ("labels", "parent", "priority", "components", "assignee")
        for v in (7, [None], [{}], {"x": 1}, {"name": []})]  # fmt: skip
GOOD = ["northwind", "web-app", 41, 9004, "C07GENERAL", "1765965600.000200", "update", "create"]
GOOD += ["remove", "add", "OPS-7", "Reading list.md", "/workspace/web-app/README.md", "daily"]
GOOD += ["append", "heading", "frontmatter", "block", "tags", "1765962000789", True]


@pytest.fixture(scope="module")
def worlds():
    from conftest import DEV_TASKS

    return {
        m: json.loads((DEV_TASKS / f"{t}.json").read_text(encoding="utf-8"))["initial_state"]
        for m, t in WORLDS.items()
    }


@pytest.mark.parametrize("module", WORLDS, ids=lambda m: m.SERVER_NAME)
def test_no_arguments_crash_a_mock(module, worlds):
    rng, crashes = random.Random(1), set()
    known = {
        "owner": "northwind", "repo": "web-app", "issue_number": 41, "issue_key": "PAY-3",
        "project_key": "PAY", "issue_type": "Bug", "channel_id": "C07DEPLOYS", "period": "daily",
        "thread_id": "1765962000789", "thread_ts": "1765965600.000200", "title": "t", "text": "t",
        "timestamp": "1765965600.000200", "filepath": "Reading list.md", "content": "x",
        "path": "/workspace/web-app/README.md", "summary": "s", "body": "b", "method": "update",
        "source": "/workspace/web-app/README.md", "destination": "/workspace/archive/r.md",
    }  # fmt: skip
    for tool in module.DEFINITIONS:
        props = tool["input_schema"].get("properties", {})
        for _ in range(250):
            args = {k: known[k] for k in props if k in known}
            for name in rng.sample(sorted(props), min(len(props), rng.randint(1, 3))):
                args[name] = rng.choice(BAD if rng.random() < 0.7 else GOOD)
            state = MockState(worlds[module])
            module.handle(state, tool["name"], copy.deepcopy(args))
            crashes |= {f"{e[:110]} <- {str(args)[:160]}" for e in state.internal_errors[:1]}
    by_error = {c.split("(")[0]: c for c in sorted(crashes)}  # one line per tool and error type
    assert not by_error, "\n".join(by_error.values())
