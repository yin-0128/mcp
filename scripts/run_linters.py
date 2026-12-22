"""Run the study's linters on saved definitions and keep their raw output.

    python scripts/run_linters.py <linters folder>

The folder is outside the project. It holds `env/` (a Python environment with mcp-contrast
0.1.0) and `downloads/mcp-lint/` (mcp-lint at a fixed commit). Each linter gets a file with
tool definitions and nothing else: no client configuration, command or address, so no MCP
server is started or contacted. Default settings (docs/linter-study.md).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from workbench.linter_study import toolsets

OUT = Path(__file__).resolve().parent.parent / "results" / "linters"


def main(folder: Path) -> None:
    python = folder / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    inputs, neutral = folder / "input", folder / "cwd"
    inputs.mkdir(exist_ok=True)
    neutral.mkdir(exist_ok=True)  # an empty working folder, so no settings file is picked up
    commands = {
        "mcp-contrast": ["-m", "mcp_contrast", "check", "{file}", "--format", "json"],
        "mcp-lint": [
            str(folder / "downloads" / "mcp-lint" / "mcp_lint.py"),
            "audit",
            "{file}",
            "--json",
        ],
    }
    env = os.environ | {"PYTHONUTF8": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}
    hashes = {}
    for name, tools in toolsets().items():
        text = json.dumps({"tools": tools}, indent=1, ensure_ascii=False)
        file = inputs / f"{name}.json"
        file.write_text(text, encoding="utf-8", newline="\n")
        hashes[name] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        for linter, args in commands.items():
            out = OUT / linter / f"{name}.json"
            if out.exists():
                raise SystemExit(f"{out} exists; raw output is never overwritten")
            done = subprocess.run(
                [str(python), *(a.format(file=file) for a in args)],
                cwd=neutral,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if done.returncode not in (0, 1):  # 1 means "found problems"
                raise SystemExit(f"{linter} failed on {name}: {done.stderr}")
            json.loads(done.stdout)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(done.stdout, encoding="utf-8", newline="\n")
    text = json.dumps(hashes, indent=2) + "\n"
    (OUT / "input-sha256.json").write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(hashes)} toolsets, output in {OUT}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
