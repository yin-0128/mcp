"""Mock Slack and Teams in one server, serving the copied real tool definitions unchanged.

Tool names, descriptions and input schemas come from `definitions/slack/` and
`definitions/teams/` (third-party text, see their licences). The behaviour behind them is
ours, written to the state rules in `docs/mock-slack-teams.md`. Nothing here talks to a real
service.

The low-level SDK server is used because `MCPServer` would rebuild each schema from a Python
signature; this way the model sees exactly the copied definitions.

Error behaviour follows each real server:
- Slack (archived reference server) never sets isError. Missing arguments come back as
  `{"error": "..."}` and Slack API problems as `{"ok": false, "error": "..."}`.
- Teams (built on MCPServer) answers bad input or a failure with isError.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from mcp import types
from mcp.server.lowlevel import Server

from mock_servers.common import MockState
from workbench.definitions import tool_definitions

SERVER_NAME = "slack-teams"
SLACK_TOOLS = {t["name"]: t for t in tool_definitions("slack")}
TEAMS_TOOLS = {t["name"]: t for t in tool_definitions("teams")}
BOT_USER = "U00BOT"


def server_of(tool_name: str) -> str:
    """Which real server a tool comes from, for tool keys such as `slack/slack_post_message`."""
    if tool_name in SLACK_TOOLS:
        return "slack"
    if tool_name in TEAMS_TOOLS:
        return "teams"
    raise KeyError(tool_name)


class TeamsError(Exception):
    """An error the Teams server would report with isError."""


class SlackError(Exception):
    """An error the Slack server throws and returns as `{"error": ...}` text."""


# ---------------------------------------------------------------- argument checks (Teams)

_TYPES: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, int | float) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def _matches(schema: dict[str, Any], value: Any) -> str | None:
    if "anyOf" in schema:
        errors = [_matches(s, value) for s in schema["anyOf"]]
        return None if any(e is None for e in errors) else errors[0]
    kind = schema.get("type")
    if kind and not _TYPES[kind](value):
        return f"expected {kind}"
    if isinstance(value, str) and len(value) < schema.get("minLength", 0):
        return f"at least {schema['minLength']} character(s) required"
    if isinstance(value, int | float) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            return f"must be >= {schema['minimum']}"
        if "maximum" in schema and value > schema["maximum"]:
            return f"must be <= {schema['maximum']}"
    return None


def validate_teams(schema: dict[str, Any], args: dict[str, Any]) -> dict[str, Any]:
    """Check arguments the way pydantic would for these simple schemas; fill defaults."""
    props = schema.get("properties", {})
    problems = [
        f"{name}: field required" for name in schema.get("required", []) if name not in args
    ]
    for name, value in args.items():
        if name in props and (msg := _matches(props[name], value)):
            problems.append(f"{name}: {msg}")
    if problems:
        raise TeamsError("Invalid arguments: " + "; ".join(problems))
    filled = {name: p["default"] for name, p in props.items() if "default" in p}
    filled.update({k: v for k, v in args.items() if k in props})
    return filled


# ---------------------------------------------------------------- Slack behaviour


def _slack_messages(data: dict[str, Any], channel_id: Any) -> list[dict[str, Any]] | None:
    channel = data["slack"]["channels"].get(channel_id) if isinstance(channel_id, str) else None
    return None if channel is None else channel["messages"]


def _next_ts(data: dict[str, Any]) -> str:
    stamps = [
        float(ts)
        for ch in data["slack"]["channels"].values()
        for m in ch["messages"]
        for ts in [m["ts"], *(r["ts"] for r in m["replies"])]
    ]
    return f"{max(stamps, default=1765000000.0) + 0.0001:.6f}"


def _find(messages: list[dict[str, Any]], ts: Any) -> dict[str, Any] | None:
    return next((m for m in messages if m["ts"] == str(ts)), None)


def _not_ok(error: str) -> dict[str, Any]:
    return {"ok": False, "error": error}


def slack_call(data: dict[str, Any], name: str, args: dict[str, Any]) -> Any:
    slack = data["slack"]

    def need(*keys: str) -> None:
        if not all(args.get(k) for k in keys):
            raise SlackError(
                f"Missing required argument{'s' if len(keys) > 1 else ''}: " + " and ".join(keys)
            )

    if name == "slack_list_channels":
        limit = min(int(args.get("limit") or 100), 200)
        channels = [
            {"id": c["id"], "name": c["name"], "is_channel": True}
            for c in slack["channels"].values()
        ][:limit]
        return {"ok": True, "channels": channels, "response_metadata": {"next_cursor": ""}}
    if name == "slack_post_message":
        need("channel_id", "text")
        messages = _slack_messages(data, args["channel_id"])
        if messages is None:
            return _not_ok("channel_not_found")
        msg = {
            "ts": _next_ts(data),
            "user": BOT_USER,
            "text": args["text"],
            "reactions": [],
            "replies": [],
        }
        messages.append(msg)
        return {
            "ok": True,
            "channel": args["channel_id"],
            "ts": msg["ts"],
            "message": {"user": BOT_USER, "text": msg["text"], "ts": msg["ts"]},
        }
    if name == "slack_reply_to_thread":
        need("channel_id", "thread_ts", "text")
        messages = _slack_messages(data, args["channel_id"])
        if messages is None:
            return _not_ok("channel_not_found")
        parent = _find(messages, args["thread_ts"])
        if parent is None:
            return _not_ok("thread_not_found")
        reply = {"ts": _next_ts(data), "user": BOT_USER, "text": args["text"]}
        parent["replies"].append(reply)
        return {
            "ok": True,
            "channel": args["channel_id"],
            "ts": reply["ts"],
            "message": {**reply, "thread_ts": parent["ts"]},
        }
    if name == "slack_add_reaction":
        need("channel_id", "timestamp", "reaction")
        messages = _slack_messages(data, args["channel_id"])
        if messages is None:
            return _not_ok("channel_not_found")
        msg = _find(messages, args["timestamp"])
        if msg is None:
            return _not_ok("message_not_found")
        reaction = str(args["reaction"]).strip(":")
        if reaction in msg["reactions"]:
            return _not_ok("already_reacted")
        msg["reactions"].append(reaction)
        return {"ok": True}
    if name == "slack_get_channel_history":
        need("channel_id")
        messages = _slack_messages(data, args["channel_id"])
        if messages is None:
            return _not_ok("channel_not_found")
        limit = int(args.get("limit") or 10)
        newest_first = sorted(messages, key=lambda m: float(m["ts"]), reverse=True)[:limit]
        return {
            "ok": True,
            "messages": [_slack_message_view(m) for m in newest_first],
            "has_more": len(messages) > limit,
        }
    if name == "slack_get_thread_replies":
        need("channel_id", "thread_ts")
        messages = _slack_messages(data, args["channel_id"])
        if messages is None:
            return _not_ok("channel_not_found")
        parent = _find(messages, args["thread_ts"])
        if parent is None:
            return _not_ok("thread_not_found")
        replies = [{**r, "thread_ts": parent["ts"]} for r in parent["replies"]]
        return {"ok": True, "messages": [_slack_message_view(parent), *replies]}
    if name == "slack_get_users":
        limit = min(int(args.get("limit") or 100), 200)
        members = [
            {
                "id": u["id"],
                "name": u["name"],
                "real_name": u["real_name"],
                "profile": {"real_name": u["real_name"], "title": u["title"]},
            }
            for u in slack["users"].values()
        ][:limit]
        return {"ok": True, "members": members, "response_metadata": {"next_cursor": ""}}
    if name == "slack_get_user_profile":
        need("user_id")
        user = slack["users"].get(args["user_id"])
        if user is None:
            return _not_ok("user_not_found")
        return {
            "ok": True,
            "profile": {
                "real_name": user["real_name"],
                "title": user["title"],
                "display_name": user["name"],
            },
        }
    raise SlackError(f"Unknown tool: {name}")


def _slack_message_view(m: dict[str, Any]) -> dict[str, Any]:
    view = {"type": "message", "user": m["user"], "text": m["text"], "ts": m["ts"]}
    if m["replies"]:
        view.update(thread_ts=m["ts"], reply_count=len(m["replies"]))
    if m["reactions"]:
        view["reactions"] = [{"name": r, "count": 1} for r in m["reactions"]]
    return view


# ---------------------------------------------------------------- Teams behaviour


def _member(data: dict[str, Any], name: str | None) -> dict[str, Any] | None:
    if name is None:
        return None
    return next((m for m in data["teams"]["members"].values() if m["name"] == name), None)


def _thread(data: dict[str, Any], thread_id: str) -> dict[str, Any]:
    thread = data["teams"]["threads"].get(thread_id)
    if thread is None:
        raise TeamsError(f"Thread {thread_id} not found")
    return thread


def _paged(items: list[dict[str, Any]], limit: int) -> dict[str, Any]:
    return {"cursor": None, "limit": limit, "total": len(items), "items": items[:limit]}


def teams_call(data: dict[str, Any], name: str, args: dict[str, Any]) -> Any:
    args = validate_teams(TEAMS_TOOLS[name]["input_schema"], args)
    teams = data["teams"]
    if name == "start_thread":
        new_id = str(max((int(i) for i in teams["threads"]), default=1765000000000) + 1)
        member = _member(data, args.get("member_name"))
        content = f"<at>{member['name']}</at> {args['content']}" if member else args["content"]
        teams["threads"][new_id] = {
            "thread_id": new_id,
            "title": args["title"],
            "content": content,
            "mentions": [member["name"]] if member else [],
            "replies": [],
        }
        return {"thread_id": new_id, "title": args["title"], "content": content}
    if name == "update_thread":
        thread = _thread(data, args["thread_id"])
        member = _member(data, args.get("member_name"))
        content = f"<at>{member['name']}</at> {args['content']}" if member else args["content"]
        message_id = str(int(thread["thread_id"]) + 1000 + len(thread["replies"]) + 1)
        thread["replies"].append(
            {
                "message_id": message_id,
                "content": content,
                "mentions": [member["name"]] if member else [],
            }
        )
        return {"thread_id": thread["thread_id"], "message_id": message_id, "content": content}
    if name == "read_thread":
        thread = _thread(data, args["thread_id"])
        items = [
            {
                "thread_id": thread["thread_id"],
                "message_id": r["message_id"],
                "content": r["content"],
            }
            for r in thread["replies"]
        ]
        return _paged(items, args["limit"])
    if name == "list_threads":
        items = [
            {
                "thread_id": t["thread_id"],
                "message_id": t["thread_id"],
                "content": f"# **{t['title']}**\n{t['content']}",
            }
            for t in teams["threads"].values()
        ]
        return _paged(items, args["limit"])
    if name == "get_member_by_name":
        return _member(data, args["name"])
    if name == "list_members":
        return list(teams["members"].values())[: args["page_size"]]
    raise TeamsError(f"Unknown tool: {name}")


# ---------------------------------------------------------------- server


def _text(value: Any, is_error: bool = False) -> types.CallToolResult:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)], is_error=is_error
    )


def build_server(state: MockState) -> Server:
    listed = [
        types.Tool(name=t["name"], description=t["description"], input_schema=t["input_schema"])
        for t in [*SLACK_TOOLS.values(), *TEAMS_TOOLS.values()]
    ]

    async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
        return types.ListToolsResult(tools=listed)

    async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> types.CallToolResult:
        args = dict(params.arguments or {})
        if params.name in SLACK_TOOLS:
            try:
                return _text(slack_call(state.data, params.name, args))
            except SlackError as exc:  # the real server's thrown errors, returned as text
                return _text({"error": str(exc)})
            except Exception as exc:
                state.internal_errors.append(f"{params.name}: {exc!r}")
                return _text({"error": "internal mock error"})
        if params.name in TEAMS_TOOLS:
            try:
                result = teams_call(state.data, params.name, args)
            except TeamsError as exc:
                return _text(str(exc), is_error=True)
            except Exception as exc:
                state.internal_errors.append(f"{params.name}: {exc!r}")
                return _text("internal mock error", is_error=True)
            return _text("null" if result is None else result)
        return _text(f"Unknown tool: {params.name}", is_error=True)

    return Server(SERVER_NAME, version="0.1.0", on_list_tools=list_tools, on_call_tool=call_tool)
