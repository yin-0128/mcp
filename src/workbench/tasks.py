"""Task files. Only a human sets `verified: true`; experiments refuse anything else."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, model_validator

TaskKind = Literal["one_tool", "several_acceptable", "multi_step", "no_tool"]


class StateCheck(BaseModel):
    path: str  # dotted path into the mock data, e.g. "issues.4.title"
    # line_under takes {"heading": ..., "line": ...} and looks in that section of a note.
    op: Literal["equals", "contains", "not_contains", "has_line", "line_under", "exists", "absent"]
    value: Any = None


class RequiredArgument(BaseModel):
    tool: str  # tool key, "server/name"
    arguments: dict[str, Any]


class Task(BaseModel):
    id: str
    family: str
    kind: TaskKind
    prompt: str
    server: str
    initial_state: dict[str, Any]
    acceptable_tools: list[str]
    required_arguments: list[RequiredArgument] = []
    expected_state: list[StateCheck]
    verified: bool = False
    verified_by: str | None = None
    verified_on: str | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def _check(self) -> Task:
        if self.verified and not (self.verified_by and self.verified_on):
            raise ValueError(f"{self.id}: verified tasks need verified_by and verified_on")
        if self.kind == "no_tool" and self.acceptable_tools:
            raise ValueError(f"{self.id}: a no_tool task cannot list acceptable tools")
        if self.kind != "no_tool" and not self.acceptable_tools:
            raise ValueError(f"{self.id}: list at least one acceptable tool")
        return self


class UnverifiedTasks(ValueError):
    pass


def load_tasks(folder: Path, allow_unverified: bool = False) -> list[Task]:
    files = sorted(folder.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"No task files in {folder}")
    tasks = [Task.model_validate(json.loads(f.read_text(encoding="utf-8"))) for f in files]

    ids = [t.id for t in tasks]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"Duplicate task ids: {dupes}")

    unverified = [t.id for t in tasks if not t.verified]
    if unverified and not allow_unverified:
        raise UnverifiedTasks(
            f"{len(unverified)} task(s) are not verified by a human: {unverified}. "
            "Verify them, or pass --allow-unverified for debugging only."
        )
    return tasks
