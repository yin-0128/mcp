"""Linter study (docs/linter-study.md): do linter warnings predict which tools a model mixes up?

The case table and cut-offs below copy the approved protocol. Linters see saved definitions
only. A linter's output is reduced to pairs of tool names, one list per toolset.
"""

from __future__ import annotations

import itertools
import json
import math
import random
import re
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from mock_servers.planted import Fault, all_faults
from workbench.snapshot import Snapshot

ROOT = Path(__file__).resolve().parents[2]
PAIRS = ("slack-teams", "github-jira", "obsidian-filesystem")
CUTOFF = 0.2
OTHER_CUTOFFS = (0.1, 0.5)
REPEATS = 10
SEED = 4

Pair = frozenset[str]

# family -> (key tools, tasks). gh-close-01 is added for two faults only (see `cases`).
FAMILIES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "slack_messaging": (
        ("slack_post_message",),
        ("slack-post-01", "slack-random-01", "slack-welcome-01"),
    ),
    "teams_threads": (
        ("update_thread",),
        ("teams-mention-01", "teams-reply-01", "teams-reply-02"),
    ),
    "github_issues": (("issue_write",), ("gh-create-01",)),
    "github_triage": (("issue_write",), ("gh-label-01",)),
    "jira_issues": (("jira_add_comment",), ("jira-comment-01",)),
    "jira_triage": (("jira_update_issue",), ("jira-priority-01", "jira-label-01")),
    "notes_vault": (
        ("obsidian_append_content", "obsidian_patch_content"),
        ("obs-daily-01", "obs-find-01", "obs-reading-01"),
    ),
    "workspace_files": (("edit_file",), ("fs-edit-01", "fs-todo-01")),
}

# Tools of each app that can change data, for part 2.
WRITE_TOOLS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "slack-teams": (
        ("slack_add_reaction", "slack_post_message", "slack_reply_to_thread"),
        ("start_thread", "update_thread"),
    ),
    "github-jira": (
        (
            "add_issue_comment",
            "issue_write",
            "sub_issue_write",
            "update_issue_comment",
            "update_issue_status",
        ),
        (
            "jira_add_comment",
            "jira_create_issue",
            "jira_edit_comment",
            "jira_transition_issue",
            "jira_update_issue",
        ),
    ),
    "obsidian-filesystem": (
        (
            "obsidian_append_content",
            "obsidian_delete_file",
            "obsidian_patch_content",
            "obsidian_put_content",
        ),
        ("append_file", "copy_file", "create_directory", "edit_file", "move_file", "write_file"),
    ),
}


class Case(BaseModel):
    """One fault and one task family."""

    fault: str
    type: str
    family: str
    pair: str
    changed: list[str]  # tools the fault added or changed
    key_tools: list[str]
    tasks: list[str]


def changed_tools(fault: Fault) -> list[str]:
    names = [t.name for t in fault.add_tools]
    return names + [o.tool.split("/", 1)[1] for o in fault.override_tools]


def cases() -> list[Case]:
    out = []
    for fault in all_faults():
        for family in fault.families:
            key_tools, tasks = FAMILIES[family]
            if family == "github_issues" and fault.id[:5] in ("gj-04", "gj-06"):
                tasks = (*tasks, "gh-close-01")
            out.append(
                Case(
                    fault=fault.id,
                    type=fault.type,
                    family=family,
                    pair=fault.pair,
                    changed=changed_tools(fault),
                    key_tools=list(key_tools),
                    tasks=list(tasks),
                )
            )
    return out


def toolsets() -> dict[str, list[dict[str, Any]]]:
    """What a linter reads: the three real toolsets, and each with one fault applied."""
    real = {}
    for pair in PAIRS:
        text = (ROOT / "toolsets" / f"{pair}.json").read_text(encoding="utf-8")
        real[pair] = {
            t.name: {"name": t.name, "description": t.description, "inputSchema": t.input_schema}
            for t in Snapshot.model_validate_json(text).tools
        }
    out = {pair: list(tools.values()) for pair, tools in real.items()}
    for fault in all_faults():
        tools = {name: dict(tool) for name, tool in real[fault.pair].items()}
        for o in fault.override_tools:
            tool = tools[o.tool.split("/", 1)[1]]
            if o.description is not None:
                tool["description"] = o.description
            if o.input_schema is not None:
                tool["inputSchema"] = o.input_schema
        for t in fault.add_tools:
            tools[t.name] = {
                "name": t.name,
                "description": t.description,
                "inputSchema": t.input_schema,
            }
        out[fault.id] = list(tools.values())
    return out


# ---------------------------------------------------------------- warnings


def read_warnings(linter: str, folder: Path = ROOT / "results" / "linters") -> dict[str, set[Pair]]:
    """The pairs each linter warned about, per toolset, from its raw output."""
    out = {}
    for path in sorted((folder / linter).glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if linter == "mcp-contrast":
            # "clean" pairs are similar pairs it judged to be fine, so they are not warnings.
            pairs = {frozenset(t["name"] for t in f["tools"]) for f in data["findings"]}
        else:
            pairs = {
                frozenset((tool["name"], re.match(r"near-duplicate of '(.+?)' ", f["hint"])[1]))
                for tool in data["tools"]
                for f in tool["findings"]
                if f["rule"] == "near-duplicate-names"
            }
        out[path.stem] = pairs
    return out


def case_warned(case: Case, warned: dict[str, set[Pair]]) -> bool:
    wanted = {frozenset(p) for p in itertools.product(case.changed, case.key_tools)}
    return bool(wanted & warned[case.fault])


def _words(tool: dict[str, Any]) -> list[str]:
    return re.findall(r"[a-z0-9]+", f"{tool['name']} {tool['description']}".lower())


def word_overlap(tools: list[dict[str, Any]]) -> list[tuple[float, Pair]]:
    """TF-IDF cosine similarity of name plus description for every pair, highest first."""
    counts = {t["name"]: Counter(_words(t)) for t in tools}
    seen_in = Counter(w for c in counts.values() for w in c)
    vectors = {}
    for name, c in counts.items():
        v = {w: n * math.log(len(tools) / seen_in[w]) for w, n in c.items()}
        length = math.sqrt(sum(x * x for x in v.values()))
        vectors[name] = {w: x / length for w, x in v.items()} if length else {}
    scored = []
    for a, b in itertools.combinations(sorted(vectors), 2):
        score = sum(x * vectors[b].get(w, 0.0) for w, x in vectors[a].items())
        scored.append((score, a, b))
    scored.sort(key=lambda s: (-s[0], s[1], s[2]))
    return [(score, frozenset((a, b))) for score, a, b in scored]


def word_overlap_warnings(warned: dict[str, set[Pair]]) -> dict[str, set[Pair]]:
    """In each toolset, warn about as many pairs as the linter did, most similar first."""
    tools = toolsets()
    return {k: {p for _, p in word_overlap(tools[k])[: len(w)]} for k, w in warned.items()}


# ---------------------------------------------------------------- mix-ups


def read_trials(path: Path) -> list[dict[str, Any]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    if any(r.get("fake") for r in records):
        raise ValueError(f"{path.name}: fake-model records are not results")
    return [r for r in records if r["outcome"] != "infrastructure_error"]


def called(record: dict[str, Any], names: set[str]) -> bool:
    return any(c["tool"].split("/", 1)[-1] in names for c in record["tool_calls"])


def mix_ups(case: Case, records: list[dict[str, Any]]) -> tuple[int, int]:
    """(trials that called a changed tool, all trials). Refuses an incomplete or wrong run."""
    mine = [r for r in records if r["task_id"] in case.tasks]
    seen = Counter((r["task_id"], r["repeat"]) for r in mine)
    if seen != Counter(itertools.product(case.tasks, range(REPEATS))):
        raise ValueError(f"{case.fault}/{case.family}: expected {REPEATS} trials of each task")
    if any(r["faults"] != [case.fault] or r["condition"] != "added" for r in mine):
        raise ValueError(f"{case.fault}/{case.family}: records from another condition")
    return sum(called(r, set(case.changed)) for r in mine), len(mine)


def real_pairs(
    pair: str, records: list[dict[str, Any]], right_tools: dict[str, set[str]]
) -> dict[Pair, float]:
    """Mix-up rate of every cross-app pair of write tools, in the worse direction."""
    out = {}
    for a, b in itertools.product(*WRITE_TOOLS[pair]):
        rates = []
        for right, wrong in ((a, b), (b, a)):
            trials = [r for r in records if right in right_tools[r["task_id"]]]
            if trials:
                rates.append(sum(called(r, {wrong}) for r in trials) / len(trials))
        if rates:
            out[frozenset((a, b))] = max(rates)
    return out


# ---------------------------------------------------------------- statistics


def difference(rows: list[tuple[bool, bool]]) -> float | None:
    """Rows are (warned, mixed up). Share warned among mixed-up cases minus share warned among
    the others; None if one of the two groups is empty."""
    mixed = [w for w, m in rows if m]
    others = [w for w, m in rows if not m]
    if not mixed or not others:
        return None
    return sum(mixed) / len(mixed) - sum(others) / len(others)


def interval(
    rows: list[tuple[bool, bool]], resamples: int = 10_000, seed: int = 0
) -> tuple[float, float]:
    """95% bootstrap interval over cases. A resample with an empty group is drawn again."""
    if difference(rows) is None:
        raise ValueError("needs at least one mixed-up case and one other")
    rng = random.Random(seed)
    values: list[float] = []
    while len(values) < resamples:
        d = difference(rng.choices(rows, k=len(rows)))
        if d is not None:
            values.append(d)
    values.sort()
    return values[int(0.025 * resamples)], values[int(0.975 * resamples) - 1]


def verdict(rows: list[tuple[bool, bool]]) -> str:
    mixed = sum(m for _, m in rows)
    if mixed < 5 or len(rows) - mixed < 5:
        return "cannot be judged"
    return "informative" if interval(rows)[0] > 0 else "not shown"
