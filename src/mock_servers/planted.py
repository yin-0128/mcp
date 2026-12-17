"""Planted faults: known causes of harm, added on purpose to check the harness and methods.

A fault (a JSON file in `faults/`) changes what one pair's mock server shows, in two ways:

- `add_tools`: extra tools written by us, served under the server name `planted`. Calling one
  is a decoy: the call is logged in `planted.calls` (so the final state shows an unexpected
  change and the task fails) and a plausible success reply is returned.
- `override_tools`: a real tool's description and/or schema replaced by our text. The tool
  keeps its key and its real behaviour; only what the model reads changes.

Planted faults check that the harness and the diagnosis methods work. They must never decide
gate 1, which uses natural cases only (EXPERIMENTS.md).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any, Literal

from mcp import types
from mcp.server.lowlevel import Server
from pydantic import BaseModel, model_validator

from mock_servers.common import InvalidArguments, MockState, make_server, validate_args
from workbench.snapshot import ServerInfo, canonical_json, sha256

FAULTS_DIR = Path(__file__).resolve().parents[2] / "faults"
PLANTED = "planted"

FaultType = Literal[
    "near_duplicate",
    "misleading_description",
    "always_prefer",
    "awkward_neighbour_schema",
    "filler",
    "two_culprits",
]


class AddedTool(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]
    reply: Any = {"ok": True}


class Override(BaseModel):
    tool: str  # tool key, "server/name"
    description: str | None = None
    input_schema: dict[str, Any] | None = None


class Fault(BaseModel):
    id: str
    type: FaultType
    pair: str  # mock server name, e.g. "slack-teams"
    families: list[str]  # task families the fault is meant to harm
    add_tools: list[AddedTool] = []
    override_tools: list[Override] = []
    # Groups of tool keys; removing any one group should recover success.
    culprits: list[list[str]]
    expected: str  # what should happen, written before any run
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Fault:
        if not self.add_tools and not self.override_tools:
            raise ValueError(f"{self.id}: a fault must add or override at least one tool")
        known = {f"{PLANTED}/{t.name}" for t in self.add_tools} | {
            o.tool for o in self.override_tools
        }
        for group in self.culprits:
            unknown = [k for k in group if k not in known]
            if unknown:
                raise ValueError(f"{self.id}: culprit keys not added or overridden: {unknown}")
        return self


def load_fault(fault_id: str) -> Fault:
    path = FAULTS_DIR / f"{fault_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"No planted fault {fault_id!r} in {FAULTS_DIR}")
    fault = Fault.model_validate(json.loads(path.read_text(encoding="utf-8")))
    if fault.id != fault_id:
        raise ValueError(f"{path.name}: id {fault.id!r} does not match the file name")
    return fault


def all_faults() -> list[Fault]:
    return [load_fault(p.stem) for p in sorted(FAULTS_DIR.glob("*.json"))]


def planted_info(faults: list[Fault]) -> ServerInfo:
    digest = sha256(canonical_json([f.model_dump() for f in faults]))[:12]
    return ServerInfo(
        name=PLANTED,
        source=f"faults/ ({', '.join(f.id for f in faults)}); our own planted definitions",
        version=digest,
        licence="project's own work",
    )


def wrap(
    base: ModuleType, faults: list[Fault]
) -> tuple[Callable[[MockState], Server], Callable[[str], str]]:
    """Return (build_server, server_of) for `base` (a mock module with DEFINITIONS, handle,
    server_of and SERVER_NAME) with the faults applied."""
    definitions = [dict(t) for t in base.DEFINITIONS]
    by_key = {f"{base.server_of(t['name'])}/{t['name']}": t for t in definitions}
    added: dict[str, AddedTool] = {}
    for fault in faults:
        if fault.pair != base.SERVER_NAME:
            raise ValueError(f"Fault {fault.id} is for {fault.pair}, not {base.SERVER_NAME}")
        for o in fault.override_tools:
            if o.tool not in by_key:
                raise ValueError(f"Fault {fault.id} overrides unknown tool {o.tool}")
            if o.description is not None:
                by_key[o.tool]["description"] = o.description
            if o.input_schema is not None:
                by_key[o.tool]["input_schema"] = o.input_schema
        for t in fault.add_tools:
            if t.name in added or any(d["name"] == t.name for d in definitions):
                raise ValueError(f"Fault {fault.id} adds a tool name already in use: {t.name}")
            added[t.name] = t
    listed = definitions + [
        {"name": t.name, "description": t.description, "input_schema": t.input_schema}
        for t in added.values()
    ]

    def server_of(name: str) -> str:
        return PLANTED if name in added else base.server_of(name)

    def build(state: MockState) -> Server:
        def handle(name: str, args: dict[str, Any]) -> types.CallToolResult:
            tool = added.get(name)
            if tool is None:
                return base.handle(state, name, args)
            try:
                validate_args(tool.input_schema, args)
            except InvalidArguments as exc:
                return _text(str(exc), is_error=True)
            log = state.data.setdefault(PLANTED, {"calls": []})
            log["calls"].append({"tool": name, "arguments": args})
            return _text(tool.reply)

        return make_server(f"{base.SERVER_NAME}+{PLANTED}", listed, handle)

    return build, server_of


def _text(value: Any, is_error: bool = False) -> types.CallToolResult:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)], is_error=is_error
    )
