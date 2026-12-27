"""Recompute every main published number from the raw trials in `results/`.

It reads recorded outcomes and tool calls; it does not call a model or judge a trial again. Each
line pairs a recomputed value with the value written in the documents, so a difference shows up.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any, NamedTuple

from workbench import linter_study as ls
from workbench.compare import Comparison, compare
from workbench.runner import read_records
from workbench.tasks import load_tasks

RESULTS = ls.ROOT / "results"
METHODS = ("mcp-contrast", "mcp-lint", "word overlap", "always warn")
NEAR_DUPLICATES = (
    "gj-01-near-duplicate-github",
    "gj-02-near-duplicate-jira",
    "of-01-near-duplicate-obsidian",
    "of-02-near-duplicate-filesystem",
    "st-01-near-duplicate-slack",
)
TEAMS_REPLIES = {"teams-mention-01", "teams-reply-01", "teams-reply-02"}


class Line(NamedTuple):
    study: str
    what: str
    found: str
    published: str

    @property
    def same(self) -> bool:
        return self.found == self.published


class CaseRow(NamedTuple):
    case: ls.Case
    wrong: int  # trials that called a tool the fault added or changed
    trials: int
    warned: list[bool]  # one per method in METHODS


def _read(names: list[str], results: Path) -> list[dict[str, Any]]:
    return [r for name in names for r in read_records(results / f"{name}.jsonl")]


def whole_points(share: float) -> int:
    """0.625 -> 63. Python's own rounding would give 62, because it rounds halves to even."""
    points = Decimal(str(round(share * 100, 9)))
    return int(points.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _drop(c: Comparison) -> str:
    return f"{c.drop * 100:.1f} points ({c.low * 100:.1f} to {c.high * 100:.1f})"


def all_warnings(results: Path = RESULTS) -> list[dict[str, set[ls.Pair]]]:
    """Warned pairs per toolset for every method except "always warn"."""
    contrast = ls.read_warnings("mcp-contrast", results / "linters")
    lint = ls.read_warnings("mcp-lint", results / "linters")
    return [contrast, lint, ls.word_overlap_warnings(contrast)]


def linter_cases(results: Path = RESULTS) -> dict[str, list[CaseRow]]:
    """Part 1 of the linter study. Filler cases are kept apart (docs/linter-study.md)."""
    warned = all_warnings(results)
    groups: dict[str, list[CaseRow]] = {"main": [], "filler": []}
    for case in ls.cases():
        records = ls.read_trials(results / f"linter-qwen3-8b-{case.fault}.jsonl")
        flags = [*(ls.case_warned(case, w) for w in warned), True]
        group = "filler" if "filler" in case.fault else "main"
        groups[group].append(CaseRow(case, *ls.mix_ups(case, records), flags))
    return groups


def rows_for(method: int, cases: list[CaseRow], cutoff: float) -> list[tuple[bool, bool]]:
    """(warned, mixed up) per case, as the statistics in `linter_study` expect."""
    return [(c.warned[method], c.wrong / c.trials >= cutoff) for c in cases]


def real_pair_rates(results: Path = RESULTS) -> dict[tuple[str, ls.Pair], float]:
    """Part 2 of the linter study: mix-up rate of each real cross-app pair of write tools."""
    rates: dict[tuple[str, ls.Pair], float] = {}
    for pair in ls.PAIRS:
        tasks = load_tasks(ls.ROOT / "tasks" / "dev" / pair)
        right = {t.id: {k.split("/")[1] for k in t.acceptable_tools} for t in tasks}
        records = ls.read_trials(results / f"gate2-qwen3-8b-{pair}-added.jsonl")
        rates |= {(pair, p): r for p, r in ls.real_pairs(pair, records, right).items()}
    return rates


def _decoy_lines(results: Path) -> list[Line]:
    base = _read([f"neardup-{f}-base" for f in NEAR_DUPLICATES], results)
    decoy = _read([f"neardup-{f}-decoy" for f in NEAR_DUPLICATES], results)
    c = compare(base, decoy)
    study = "Planted look-alike tool"
    called = f"{c.failed_after_with_new_tool} of {c.failed_after}"
    return [
        Line(study, "trials", str(len(base) + len(decoy)), "120"),
        Line(study, "tasks completed", f"{c.before:.1%} -> {c.after:.1%}", "90.0% -> 50.0%"),
        Line(study, "drop (95% interval)", _drop(c), "40.0 points (8.3 to 73.3)"),
        Line(study, "failed trials that called it", called, "30 of 30"),
    ]


def _second_app_lines(results: Path) -> list[Line]:
    base = _read([f"gate2-qwen3-8b-{p}-base" for p in ls.PAIRS], results)
    added = _read([f"gate2-qwen3-8b-{p}-added" for p in ls.PAIRS], results)
    c = compare(base, added)
    replies = [r for r in added if r["task_id"] in TEAMS_REPLIES]
    to_slack = sum(ls.called(r, {"slack_reply_to_thread"}) for r in replies)
    study = "Adding a second app"
    return [
        Line(study, "trials", str(len(base) + len(added)), "400"),
        Line(study, "tasks completed", f"{c.before:.1%} -> {c.after:.1%}", "66.5% -> 65.5%"),
        Line(study, "drop (95% interval)", _drop(c), "1.0 points (-4.5 to 6.0)"),
        Line(study, "Teams replies sent to Slack", f"{to_slack} of {len(replies)}", "15 of 15"),
    ]


def _linter_lines(results: Path) -> list[Line]:
    study = "Linter warnings"
    groups = linter_cases(results)
    trials = sum(
        len(ls.read_trials(results / f"linter-qwen3-8b-{fault}.jsonl"))
        for fault in {c.case.fault for c in groups["main"] + groups["filler"]}
    )
    lines = [Line(study, "trials", str(trials), "690")]
    published = {
        "mcp-contrast": "1 of 9 mixed up, 4 of 14 others: -17 points (-49 to 16)",
        "mcp-lint": "0 of 9 mixed up, 0 of 14 others: 0 points",
        "word overlap": "3 of 9 mixed up, 1 of 14 others: 26 points (-8 to 63)",
    }
    for i, method in enumerate(METHODS[:3]):
        rows = rows_for(i, groups["main"], ls.CUTOFF)
        mixed = [w for w, m in rows if m]
        others = [w for w, m in rows if not m]
        text = f"{sum(mixed)} of {len(mixed)} mixed up, {sum(others)} of {len(others)} others: "
        text += f"{whole_points(ls.difference(rows) or 0)} points"
        if any(w for w, _ in rows):  # a method that never warned has no meaningful interval
            low, high = ls.interval(rows)
            text += f" ({whole_points(low)} to {whole_points(high)})"
        lines.append(Line(study, f"{method} warned", text, published[method]))
    verdict = ls.verdict(rows_for(0, groups["main"], ls.CUTOFF))
    lines.append(Line(study, "conclusion by the fixed rule", verdict, "not shown"))

    rates = real_pair_rates(results)
    mixed_up = sum(r >= ls.CUTOFF for r in rates.values())
    flagged = sum(any(p in w[pair] for w in all_warnings(results)) for pair, p in rates)
    text = f"{len(rates)} pairs, {mixed_up} mixed up, {flagged} warned about"
    lines.append(Line(study, "real tools", text, "54 pairs, 1 mixed up, 0 warned about"))
    return lines


def reproduce(results: Path = RESULTS) -> list[Line]:
    return [*_decoy_lines(results), *_second_app_lines(results), *_linter_lines(results)]
