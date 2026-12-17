"""What every model client returns, and the errors the runner tells apart."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel

from workbench.snapshot import ToolDef


class ToolCall(BaseModel):
    name: str
    arguments: dict[str, Any]


class ModelReply(BaseModel):
    text: str
    tool_calls: list[ToolCall]
    raw: Any  # the provider's full response, kept so failures can be read by hand
    prompt_tokens: int | None = None
    output_tokens: int | None = None


class FormatError(Exception):
    """The model produced output that could not be read as a tool call. A model problem."""

    def __init__(self, message: str, raw: Any = None) -> None:
        super().__init__(message)
        self.raw = raw


class ModelUnavailable(Exception):
    """The runtime failed (connection, timeout, server error). Not the model's fault."""


class ContextOverflow(Exception):
    """The prompt did not fit. The whole run must stop: every later trial would be truncated."""


class ModelClient(Protocol):
    is_fake: bool

    async def describe(self) -> dict[str, Any]:
        """Model name, exact digest and settings, recorded with every trial."""
        ...

    async def chat(
        self, messages: list[dict[str, Any]], tools: list[ToolDef], seed: int
    ) -> ModelReply: ...
