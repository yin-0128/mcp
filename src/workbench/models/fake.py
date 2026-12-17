"""A scripted model for tests. Its output tests the code only and is labelled fake."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from workbench.models.base import ModelReply, ToolCall
from workbench.snapshot import ToolDef

# A policy sees the conversation so far and the visible tools, and returns the next reply
# (or raises, to simulate format errors and outages).
Policy = Callable[[list[dict[str, Any]], list[ToolDef]], ModelReply]


class FakeModel:
    is_fake = True

    def __init__(self, policy: Policy, label: str = "scripted") -> None:
        self.policy = policy
        self.label = label
        self.calls = 0

    async def describe(self) -> dict[str, Any]:
        return {"model": f"fake:{self.label}", "model_digest": None, "settings": {}}

    async def chat(
        self, messages: list[dict[str, Any]], tools: list[ToolDef], seed: int
    ) -> ModelReply:
        self.calls += 1
        return self.policy(messages, tools)


def reply(text: str = "", calls: list[tuple[str, dict[str, Any]]] | None = None) -> ModelReply:
    tool_calls = [ToolCall(name=n, arguments=a) for n, a in (calls or [])]
    return ModelReply(
        text=text,
        tool_calls=tool_calls,
        raw={"fake": True, "text": text, "calls": [c.model_dump() for c in tool_calls]},
        prompt_tokens=0,
        output_tokens=0,
    )


def tool_turns(messages: list[dict[str, Any]]) -> int:
    """How many assistant turns have happened, so a policy can play a fixed script."""
    return sum(1 for m in messages if m["role"] == "assistant")
