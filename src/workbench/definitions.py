"""Read the copied real tool definitions in `definitions/<server>/`.

Used by `scripts/build_toolsets.py` and by mock servers that serve these definitions, so both
describe a server in the same way and their snapshots get the same id.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from workbench.snapshot import ServerInfo

DEFINITIONS_DIR = Path(__file__).resolve().parents[2] / "definitions"


def server_info(server: str) -> ServerInfo:
    src = json.loads((DEFINITIONS_DIR / server / "source.json").read_text(encoding="utf-8"))
    return ServerInfo(
        name=server,
        source=f"{src['repository']} ({src['method']}; see definitions/{server}/source.json)",
        version=src["commit"],
        licence=src["licence"],
        captured_on=src["captured_on"],
    )


def tool_definitions(server: str) -> list[dict[str, Any]]:
    """[{name, description, input_schema}, ...] exactly as copied."""
    path = DEFINITIONS_DIR / server / "tools.json"
    return json.loads(path.read_text(encoding="utf-8"))
