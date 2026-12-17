"""Toolset snapshots with a stable hash.

The hash covers what the model can see (names, descriptions, schemas) and where each tool
came from. It leaves out the capture date, so capturing the same definitions twice gives the
same id. Tool order is excluded too: order is part of a condition, not of the toolset.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from mcp import Client
from pydantic import BaseModel


class ServerInfo(BaseModel):
    name: str
    source: str
    version: str
    licence: str
    captured_on: str | None = None


class ToolDef(BaseModel):
    server: str
    name: str
    visible_name: str
    description: str
    input_schema: dict[str, Any]
    hash: str = ""

    @property
    def key(self) -> str:
        # Two servers may offer the same tool name, so a tool is identified by both.
        return f"{self.server}/{self.name}"


class Snapshot(BaseModel):
    id: str
    servers: list[ServerInfo]
    tools: list[ToolDef]

    def tool(self, key: str) -> ToolDef:
        for tool in self.tools:
            if tool.key == key:
                return tool
        raise KeyError(key)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def tool_hash(tool: ToolDef) -> str:
    return sha256(canonical_json(tool.model_dump(exclude={"hash"})))


def make_snapshot(servers: list[ServerInfo], tools: list[ToolDef]) -> Snapshot:
    hashed = [t.model_copy(update={"hash": tool_hash(t)}) for t in tools]
    hashed.sort(key=lambda t: t.key)
    server_part = sorted(canonical_json(s.model_dump(exclude={"captured_on"})) for s in servers)
    snapshot_id = sha256(
        canonical_json({"servers": server_part, "tools": [t.hash for t in hashed]})
    )
    return Snapshot(id=snapshot_id, servers=servers, tools=hashed)


async def capture_tools(client: Client, server: str | Callable[[str], str]) -> list[ToolDef]:
    """Read tool definitions from a connected server, following pagination.

    `server` names the server, or maps each tool name to the real server it comes from
    (a mock that serves several servers' tools).
    """
    server_of = server if callable(server) else (lambda _name: server)
    tools: list[ToolDef] = []
    cursor: str | None = None
    while True:
        result = await client.list_tools(cursor=cursor)
        for t in result.tools:
            tools.append(
                ToolDef(
                    server=server_of(t.name),
                    name=t.name,
                    visible_name=t.name,
                    description=t.description or "",
                    input_schema=dict(t.input_schema),
                )
            )
        cursor = result.next_cursor
        if not cursor:
            return tools
