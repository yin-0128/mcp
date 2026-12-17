"""Which tools the model sees, and in what order."""

from __future__ import annotations

import hashlib
import random
import re

from pydantic import BaseModel

from workbench.snapshot import Snapshot, ToolDef

# The strictest common rule among tool-calling APIs. PTIM lost a run to names with spaces.
VALID_TOOL_NAME = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class InvalidToolset(ValueError):
    pass


class Condition(BaseModel):
    name: str = "base"
    # Tool keys ("server/name") to show. None means every tool in the snapshot.
    visible: list[str] | None = None


def trial_seed(run_seed: int, task_id: str, repeat: int) -> int:
    """One seed per (task, repeat), independent of the condition.

    Both sides of a paired comparison therefore get the same shuffle seed, as the protocol
    requires.
    """
    digest = hashlib.sha256(f"{run_seed}|{task_id}|{repeat}".encode()).hexdigest()
    return int(digest[:8], 16)


def arrange(snapshot: Snapshot, condition: Condition, seed: int) -> list[ToolDef]:
    if condition.visible is None:
        tools = list(snapshot.tools)
    else:
        missing = [k for k in condition.visible if k not in {t.key for t in snapshot.tools}]
        if missing:
            raise InvalidToolset(f"Condition '{condition.name}' names unknown tools: {missing}")
        tools = [snapshot.tool(k) for k in condition.visible]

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
