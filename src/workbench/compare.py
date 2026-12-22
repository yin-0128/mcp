"""Paired comparison of two sets of trials: the drop in success and its 95% interval.

The unit is the task (EXPERIMENTS.md, rule 5): repeats of one task are not independent, so
each task gives one difference, and tasks, not trials, are resampled.
"""

from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

from pydantic import BaseModel

RESAMPLES = 10_000
BOOTSTRAP_SEED = 1  # fixed, so the same records always give the same interval


class NotComparable(ValueError):
    pass


class TaskRow(BaseModel):
    task_id: str
    trials: int  # per side
    before: float  # success rate
    after: float
    new_tool_trials: int  # "after" trials that called a tool shown only on that side


class Comparison(BaseModel):
    tasks: list[TaskRow]
    before: float
    after: float
    drop: float  # before minus after, averaged over tasks
    low: float
    high: float
    failed_after: int
    failed_after_with_new_tool: int
    infrastructure_errors: int


def bootstrap(differences: list[float]) -> tuple[float, float]:
    """95% percentile interval for the mean, resampling the given values."""
    rng, n = random.Random(BOOTSTRAP_SEED), len(differences)
    means = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(RESAMPLES))
    cut = RESAMPLES * 25 // 1000
    # Rounded so that float noise around zero cannot look like an effect.
    return round(means[cut], 9), round(means[RESAMPLES - 1 - cut], 9)


def called_new_tool(before: dict[str, Any], after: dict[str, Any]) -> bool:
    """Whether the "after" trial called a tool that its "before" partner did not show: a planted
    decoy, or a tool of the added app."""
    new = set(after["visible_tools"]) - set(before["visible_tools"])
    return any(c["tool"] in new for c in after["tool_calls"])


def _condition(records: list[dict[str, Any]]) -> str:
    names = sorted({r["condition"] for r in records})
    if len(names) != 1:
        raise NotComparable(f"The trials on one side mix conditions: {names}")
    return names[0]


def _group(records: list[dict[str, Any]]) -> dict[str, dict[int, dict[str, Any]]]:
    out: dict[str, dict[int, dict[str, Any]]] = defaultdict(dict)
    for r in records:
        if r["outcome"] == "infrastructure_error":
            continue
        if r["repeat"] in out[r["task_id"]]:
            raise NotComparable(f"{r['task_id']} repeat {r['repeat']} appears twice on one side")
        out[r["task_id"]][r["repeat"]] = r
    return dict(out)


def compare(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> Comparison:
    """Compare the same tasks, repeats and seeds in two conditions."""
    a, b = _group(before), _group(after)
    if not a or set(a) != set(b):
        raise NotComparable(f"Different tasks: {sorted(a)} and {sorted(b)}")
    for key in ("model", "model_digest", "settings", "fake"):
        values = [r[key] for r in [*before, *after]]
        if any(v != values[0] for v in values):
            raise NotComparable(f"The trials differ in {key}")
    if (_condition(before), _condition(after)) == ("added", "base"):
        raise NotComparable("The sides look swapped: give the base files as BEFORE")
    rows, failed_with_new_tool = [], 0
    for task_id in sorted(a):
        left, right = a[task_id], b[task_id]
        if {k: r["seed"] for k, r in left.items()} != {k: r["seed"] for k, r in right.items()}:
            raise NotComparable(f"{task_id}: the two sides have different repeats or seeds")
        n = len(left)
        called = {k for k, r in right.items() if called_new_tool(left[k], r)}
        failed_with_new_tool += sum(right[k]["outcome"] != "success" for k in called)
        rows.append(
            TaskRow(
                task_id=task_id,
                trials=n,
                before=sum(r["outcome"] == "success" for r in left.values()) / n,
                after=sum(r["outcome"] == "success" for r in right.values()) / n,
                new_tool_trials=len(called),
            )
        )
    low, high = bootstrap([r.before - r.after for r in rows])
    failed = [r for t in b.values() for r in t.values() if r["outcome"] != "success"]
    k = len(rows)
    return Comparison(
        tasks=rows,
        before=sum(r.before for r in rows) / k,
        after=sum(r.after for r in rows) / k,
        drop=round(sum(r.before - r.after for r in rows) / k, 9),
        low=low,
        high=high,
        failed_after=len(failed),
        failed_after_with_new_tool=failed_with_new_tool,
        infrastructure_errors=sum(
            r["outcome"] == "infrastructure_error" for r in [*before, *after]
        ),
    )
