"""Build the milestone 2 toolset snapshots from `definitions/` and report their size.

Each pair becomes one snapshot in `toolsets/`, with source, commit and licence recorded per
server (LICENSING.md rule 1). The size uses the same estimate as the runner's fit check.

Usage: uv run python scripts/build_toolsets.py
"""

from __future__ import annotations

from pathlib import Path

from workbench.budget import TEMPLATE_OVERHEAD_TOKENS, estimate_tokens
from workbench.definitions import server_info, tool_definitions
from workbench.runner import SYSTEM_PROMPT
from workbench.snapshot import ServerInfo, ToolDef, make_snapshot

ROOT = Path(__file__).resolve().parent.parent
PAIRS = {
    "github-jira": ["github", "jira"],
    "slack-teams": ["slack", "teams"],
    "obsidian-filesystem": ["obsidian", "filesystem"],
}


def load(server: str) -> tuple[ServerInfo, list[ToolDef]]:
    tools = [
        ToolDef(
            server=server,
            name=t["name"],
            visible_name=t["name"],
            description=t["description"],
            input_schema=t["input_schema"],
        )
        for t in tool_definitions(server)
    ]
    return server_info(server), tools


REPLY_TOKENS, STEPS = 1024, 8  # the CLI defaults (--max-reply-tokens, --step-limit)


def tool_tokens(tool: ToolDef) -> int:
    return estimate_tokens([tool], "", "") - TEMPLATE_OVERHEAD_TOKENS


def main() -> None:
    for pair, servers in PAIRS.items():
        infos, tools = [], []
        for s in servers:
            info, defs = load(s)
            infos.append(info)
            tools.extend(defs)
        snap = make_snapshot(infos, tools)
        out = ROOT / "toolsets" / f"{pair}.json"
        out.write_text(snap.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"{pair}: {len(snap.tools)} tools, id {snap.id[:12]}")
        for s in servers:
            sizes = [tool_tokens(t) for t in snap.tools if t.server == s]
            print(f"  {s}: {len(sizes)} tools, ~{sum(sizes)} tokens (largest ~{max(sizes)})")
        total = estimate_tokens(snap.tools, SYSTEM_PROMPT, "")
        needed = total + REPLY_TOKENS * STEPS
        fits = ", ".join(
            f"{n // 1024}K {'fits' if needed <= n else 'does NOT fit'}"
            for n in (16384, 24576, 32768)
        )
        print(
            f"  with system prompt and template: ~{total} tokens; plus {REPLY_TOKENS} x {STEPS}"
            f" reply reserve = ~{needed}; {fits}"
        )


if __name__ == "__main__":
    main()
