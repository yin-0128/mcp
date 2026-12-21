"""Which tools the model sees, and in what order."""

from __future__ import annotations

import hashlib
import random
import re
from typing import Literal

from pydantic import BaseModel

from workbench.snapshot import Snapshot, ToolDef
from workbench.tasks import Task

# The strictest common rule among tool-calling APIs. PTIM lost a run to names with spaces.
VALID_TOOL_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


# The server whose tools are enough for each task family (the base toolset). The other server
# of the pair is the added one. The practice mock has a single server and nothing to add.
BASE_SERVER = {
    "slack_messaging": "slack",
    "teams_threads": "teams",
    "github_issues": "github",
    "github_triage": "github",
    "jira_issues": "jira",
    "jira_triage": "jira",
    "notes_vault": "obsidian",
    "workspace_files": "filesystem",
    "issues_comment": "issues",
    "issues_create": "issues",
    "issues_no_tool": "issues",
}


class InvalidToolset(ValueError):
    pass


class Condition(BaseModel):
    # base: only the tools of the task's own server. added: every tool in the snapshot.
    name: Literal["base", "added"] = "added"


def trial_seed(run_seed: int, task_id: str, repeat: int) -> int:
    """One seed per (task, repeat), independent of the condition.

    Both sides of a paired comparison therefore get the same shuffle seed, as the protocol
    requires.
    """
    digest = hashlib.sha256(f"{run_seed}|{task_id}|{repeat}".encode()).hexdigest()
    return int(digest[:8], 16)


def arrange(snapshot: Snapshot, condition: Condition, task: Task, seed: int) -> list[ToolDef]:
    tools = list(snapshot.tools)
    if condition.name == "base":
        server = BASE_SERVER.get(task.family)
        tools = [t for t in tools if t.server == server]
        if not tools:
            raise InvalidToolset(f"{task.id}: no base server for family {task.family!r}")

    names = [t.visible_name for t in tools]
    bad = [n for n in names if not VALID_TOOL_NAME.match(n)]
    if bad:
        raise InvalidToolset(
            f"Tool names rejected by provider rules {VALID_TOOL_NAME.pattern}: {bad}"
        )
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise InvalidToolset(f"Two visible tools share a name: {dupes}. Give them prefixes.")

    # Sort first so the result depends only on the seed, not on input order.
    tools.sort(key=lambda t: t.key)
    random.Random(seed).shuffle(tools)
    return tools
