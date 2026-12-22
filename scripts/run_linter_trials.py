"""Run the 690 trials of the linter study, one results file per fault (docs/linter-study.md).

    python scripts/run_linter_trials.py

Run it again to resume: finished trials are not repeated. It refuses to start before the
linters' raw output exists, because the protocol fixes that order.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from workbench.linter_study import REPEATS, SEED, cases

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = "--model qwen3:8b --num-ctx 24576 --temperature 0.7 --condition added"


def main() -> None:
    if not (ROOT / "results" / "linters" / "input-sha256.json").exists():
        raise SystemExit("Refused: run the linters and commit their output first.")
    plan: dict[tuple[str, str], list[str]] = {}
    for case in cases():
        plan.setdefault((case.pair, case.fault), []).extend(case.tasks)
    # Slack/Teams, then GitHub/Jira, then Obsidian/filesystem, as in gate 2.
    for (pair, fault), tasks in sorted(plan.items(), key=lambda p: p[0], reverse=True):
        command = [sys.executable, "-m", "workbench.cli", "run", *SETTINGS.split()]
        command += ["--seed", str(SEED), "--repeats", str(REPEATS), "--fault", fault]
        command += ["--tasks", f"tasks/dev/{pair}", "--run-id", f"linter-qwen3-8b-{fault}"]
        for task in tasks:
            command += ["--task", task]
        subprocess.run(command, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
