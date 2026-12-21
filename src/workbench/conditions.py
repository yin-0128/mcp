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


# Server name of planted tools (mock_servers/planted.py). They are part of the fault being
# tested, so every condition shows them.
PLANTED = "planted"


class InvalidToolset(ValueError):
    pass


class Condition(BaseModel):
    # base: only the tools of the task's own server, plus any planted ones.
    # added: every tool in the snapshot.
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
        if not any(t.server == server for t in tools):
            raise InvalidToolset(f"{task.id}: no base server for family {task.family!r}")
        tools = [t for t in tools if t.server in (server, PLANTED)]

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
    # The base tools are shuffled first and everything else is slotted in afterwards, so the
    # tools shared by two conditions keep the same relative order. Otherwise a comparison would
    # change the order as well as the toolset.
    tools.sort(key=lambda t: t.key)
    base = BASE_SERVER.get(task.family)
    own = [t for t in tools if t.server == base]
    other_app = [t for t in tools if t.server not in (base, PLANTED)]
    ordered = own or other_app
    rng = random.Random(seed)
    rng.shuffle(ordered)
    # Planted tools go in last, so a fault does not move any real tool either.
    slotted = (other_app if own else []) + [t for t in tools if t.server == PLANTED]
    for tool in slotted:
        ordered.insert(rng.randint(0, len(ordered)), tool)
    return ordered
