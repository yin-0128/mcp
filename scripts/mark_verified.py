"""Mark the pair tasks as verified. For the project owner only: run it by hand.

    python scripts/mark_verified.py

Only a person may verify tasks (CLAUDE.md), so it needs a real terminal and a typed "yes".
It uses only the standard library and works from any folder.
"""

from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

DEV = Path(__file__).resolve().parent.parent / "tasks" / "dev"


def mark(folder: Path, name: str, date: str) -> int:
    """Set the three verification fields on every unverified pair task; return how many."""
    count = 0
    for path in sorted(folder.glob("*/*.json")):
        task = json.loads(path.read_text(encoding="utf-8"))
        if task["verified"]:
            continue
        task |= {"verified": True, "verified_by": name, "verified_on": date}
        text = json.dumps(task, indent=2, ensure_ascii=False) + "\n"
        path.write_text(text, encoding="utf-8", newline="\n")
        count += 1
    return count


def main() -> int:
    if not sys.stdin.isatty():
        print("Refused: run this yourself in a terminal. Only a person may verify tasks.")
        return 2
    print(f"Tasks folder: {DEV}")
    if input("Have you checked every task yourself? Type yes: ").strip().lower() != "yes":
        print("Nothing changed.")
        return 1
    count = mark(DEV, "yin-0128", str(datetime.date.today()))
    print(f"{count} tasks marked verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
