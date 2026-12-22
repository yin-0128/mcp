"""Shared by all mock servers: per-trial state, and a record of the mock's own crashes."""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from typing import Any

from mcp import types
from mcp.server.lowlevel import Server


class MockState:
    """Mutable fake data for one trial, plus crashes the harness must not blame on the model."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = copy.deepcopy(data)
        self.internal_errors: list[str] = []


class InvalidArguments(ValueError):
    """Arguments that do not match a tool's input schema."""


_TYPES: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}


def _problem(schema: dict[str, Any], value: Any) -> str | None:
    if value is None and "default" in schema and schema["default"] is None:
        return None  # an optional argument passed as null (Python servers accept it)
    if "anyOf" in schema:
        problems = [_problem(s, value) for s in schema["anyOf"]]
        return None if any(p is None for p in problems) else problems[0]
    kinds = schema.get("type")
    if kinds:
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if not any(_TYPES[k](value) for k in kinds):
            return f"expected {' or '.join(kinds)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"must be one of {schema['enum']}"
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            return f"at least {schema['minLength']} character(s) required"
        if "pattern" in schema and not re.search(schema["pattern"], value):
            return f"should match pattern {schema['pattern']!r}"
    if isinstance(value, int | float) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            return f"must be >= {schema['minimum']}"
        if "maximum" in schema and value > schema["maximum"]:
            return f"must be <= {schema['maximum']}"
    if isinstance(value, list) and isinstance(schema.get("items"), dict):
        for i, item in enumerate(value):
            if msg := _problem(schema["items"], item):
                return f"item {i}: {msg}"
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                return f"{name}: field required"
        for name, sub in schema.get("properties", {}).items():
            if name in value and (msg := _problem(sub, value[name])):
                return f"{name}: {msg}"
    return None


def validate_args(schema: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    """Check arguments against a tool's schema (required, type, enum, length,
    pattern, range), nested lists and objects included, and fill top-level defaults. Unknown
    arguments are dropped, as the real servers ignore them."""
    props = schema.get("properties", {})
    problems = [
        f"{name}: field required" for name in schema.get("required", []) if name not in args
    ]
    for name, value in args.items():
        if name in props and (msg := _problem(props[name], value)):
            problems.append(f"{name}: {msg}")
    if problems:
        raise InvalidArguments("Invalid arguments: " + "; ".join(problems))
    filled = {name: p["default"] for name, p in props.items() if "default" in p}
    filled.update({k: v for k, v in args.items() if k in props})
    return filled


def make_server(
    name: str,
    definitions: list[dict[str, Any]],
    handle: Callable[[str, dict[str, Any]], types.CallToolResult],
) -> Server:
    """A low-level MCP server listing `definitions` exactly as given and answering calls
    with `handle(name, arguments)`."""
    listed = [
        types.Tool(name=t["name"], description=t["description"], input_schema=t["input_schema"])
        for t in definitions
    ]

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=listed)

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        return handle(params.name, dict(params.arguments or {}))

    return Server(name, version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)
