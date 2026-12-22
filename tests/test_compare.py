"""The paired comparison gives known answers and refuses trials that are not a pair."""

from __future__ import annotations

import json
import math

import pytest
from typer.testing import CliRunner

from workbench.cli import app
from workbench.compare import NotComparable, bootstrap, compare


def trial(task, repeat, ok, **extra):
    return {
        "task_id": task,
        "repeat": repeat,
        "seed": repeat,
        "outcome": "success" if ok else "wrong_tool",
        "model": "m",
        "model_digest": "d",
        "settings": {"num_ctx": 1},
        "fake": True,
        "tool_calls": [],
        "condition": "base",
        "visible_tools": ["own/a"],
    } | extra


def side(successes, repeats=10, **extra):
    """One task per entry; the entry is its number of successes."""
    return [
        trial(f"t{i:02}", r, r < n, **extra)
        for i, n in enumerate(successes)
        for r in range(repeats)
    ]


def test_known_drops():
    c = compare(side([10, 10, 10]), side([0, 0, 0]))
    assert (c.before, c.after, c.drop, c.low, c.high) == (1, 0, 1, 1, 1)
    c = compare(side([7, 3, 5]), side([7, 3, 5]))
    assert (c.drop, c.low, c.high) == (0, 0, 0)
    c = compare(side([2, 2]), side([7, 7]))  # a gain is a negative drop
    assert (c.drop, c.low, c.high) == (-0.5, -0.5, -0.5)


def test_interval_matches_theory():
    # 100 tasks, half dropping fully: the mean of a resample is binomial(100, 0.5) / 100.
    low, high = bootstrap([1.0] * 50 + [0.0] * 50)
    assert low == pytest.approx(0.5 - 1.96 * math.sqrt(0.25 / 100), abs=0.011)
    assert high == pytest.approx(0.5 + 1.96 * math.sqrt(0.25 / 100), abs=0.011)


def test_six_tasks_need_three_harmed_ones():
    # A resample misses all k harmed tasks with chance ((6 - k) / 6) ** 6: 8.8% for 2, 1.6% for 3.
    assert compare(side([10] * 6), side([0, 0, 10, 10, 10, 10])).low == 0
    assert compare(side([10] * 6), side([0, 0, 0, 10, 10, 10])).low > 0


def test_tasks_not_trials_are_the_unit():
    few = compare(side([10, 5, 0, 10]), side([5, 5, 0, 0]))
    many = compare(side([100, 50, 0, 100], 100), side([50, 50, 0, 0], 100))
    assert (few.drop, few.low, few.high) == (many.drop, many.low, many.high)


BOTH = {"condition": "added", "visible_tools": ["other/x", "own/a"]}


def test_calls_to_new_tools_and_infrastructure_errors_are_counted():
    after = side([10, 8], **BOTH)
    after[-1]["tool_calls"] = [{"tool": "other/x", "arguments": {}}]
    after[-2]["tool_calls"] = [{"tool": None, "arguments": {}}, {"tool": "own/a", "arguments": {}}]
    broken = trial("t00", 0, False, **BOTH) | {"outcome": "infrastructure_error"}
    c = compare(side([10, 10]), [broken, *after])
    assert (c.failed_after, c.failed_after_with_new_tool) == (2, 1)
    assert c.infrastructure_errors == 1
    assert [t.new_tool_trials for t in c.tasks] == [0, 1] and c.tasks[0].after == 1


def test_swapped_or_mixed_conditions_are_refused():
    base, added = side([10, 10]), side([5, 5], **BOTH)
    assert compare(base, added).drop == 0.5
    with pytest.raises(NotComparable, match="swapped"):
        compare(added, base)
    with pytest.raises(NotComparable, match="mix conditions"):
        compare(base, [*added[:10], *side([10, 10])[10:]])


@pytest.mark.parametrize(
    ("after", "message"),
    [
        (side([10]), "Different tasks"),
        (side([5, 5], repeats=9), "repeats or seeds"),
        (side([10, 10], seed=99), "repeats or seeds"),
        (side([10, 10], model="other"), "differ in model"),
        (side([10, 10], settings={"num_ctx": 2}), "differ in settings"),
        (side([10, 10]) * 2, "twice"),
    ],
)
def test_unpaired_trials_are_refused(after, message):
    with pytest.raises(NotComparable, match=message):
        compare(side([10, 10]), after)


def test_command_reads_several_files_and_labels_fake_output(tmp_path):
    def write(name, records):
        path = tmp_path / name
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return str(path)

    whole, after = side([10, 10]), side([0, 0])
    args = ["compare", "--before", write("a", whole), "--after", write("b", after[:10])]
    assert CliRunner().invoke(app, args).exit_code == 2
    result = CliRunner().invoke(app, [*args, "--after", write("c", after[10:])])
    assert result.exit_code == 0 and "FAKE MODEL" in result.output
    assert "drop 100.0 points, 95% interval 100.0 to 100.0" in result.output
