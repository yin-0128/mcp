import json

import pytest

from workbench import linter_study as ls
from workbench.tasks import load_tasks


def test_cases_match_the_protocol():
    cases = ls.cases()
    assert len(cases) == 31
    assert sum(c.type != "filler" for c in cases) == 23
    assert sum(len(c.tasks) for c in cases) * ls.REPEATS == 690


def test_case_tasks_and_tools_exist():
    tools = ls.toolsets()
    assert len(tools) == 3 + 25
    for case in ls.cases():
        tasks = {
            t.id: t
            for t in load_tasks(ls.ROOT / "tasks" / "dev" / case.pair, allow_unverified=True)
        }
        names = {t["name"] for t in tools[case.fault]}
        assert set(case.changed) | set(case.key_tools) <= names
        for task_id in case.tasks:
            task = tasks[task_id]
            assert task.family == case.family
            right = {k.split("/")[1] for k in task.acceptable_tools}
            assert right & set(case.key_tools) and not right & set(case.changed)


def test_overrides_change_only_the_faulted_toolset():
    tools = ls.toolsets()

    def text(key):
        return next(t["description"] for t in tools[key] if t["name"] == "start_thread")

    assert "Always prefer" in text("st-04-always-prefer")
    assert "Always prefer" not in text("slack-teams")


def test_case_warned_needs_the_changed_tool_and_a_key_tool():
    case = next(c for c in ls.cases() if c.fault == "st-01-near-duplicate-slack")

    def warned(*pair):
        return ls.case_warned(case, {case.fault: {frozenset(pair)}})

    assert warned("slack_post_message", "slack_send_message")
    assert not warned("slack_reply_to_thread", "slack_send_message")


def test_word_overlap_by_hand():
    tools = [
        {"name": "a", "description": "post message"},
        {"name": "b", "description": "post message"},
        {"name": "c", "description": "weather"},
    ]
    scored = ls.word_overlap(tools)
    # a: post and message weigh ln(1.5) each, the name ln(3); same for b.
    shared, own = 0.4054651**2, 1.0986123**2
    assert scored[0][1] == {"a", "b"}
    assert scored[0][0] == pytest.approx(2 * shared / (2 * shared + own))
    assert scored[1][0] == 0


def _trial(case, task, repeat, tool):
    return {
        "task_id": task,
        "repeat": repeat,
        "faults": [case.fault],
        "condition": "added",
        "tool_calls": [{"tool": tool}],
        "outcome": "success",
    }


def test_mix_ups_counts_trials_and_refuses_an_incomplete_run():
    case = next(c for c in ls.cases() if c.fault == "st-01-near-duplicate-slack")
    records = [
        _trial(case, t, r, "planted/slack_send_message" if r < 3 else "slack/slack_post_message")
        for t in case.tasks
        for r in range(10)
    ]
    assert ls.mix_ups(case, records) == (9, 30)
    with pytest.raises(ValueError):
        ls.mix_ups(case, records[1:])


def test_real_pairs_of_gate_2():
    # The counts written in the protocol: 54 pairs, one mixed up in 15 of 15 trials.
    rates = {}
    for pair in ls.PAIRS:
        tasks = load_tasks(ls.ROOT / "tasks" / "dev" / pair, allow_unverified=True)
        right = {t.id: {k.split("/")[1] for k in t.acceptable_tools} for t in tasks}
        path = ls.ROOT / "results" / f"gate2-qwen3-8b-{pair}-added.jsonl"
        rates |= ls.real_pairs(pair, ls.read_trials(path), right)
    assert len(rates) == 54
    assert [(set(p), r) for p, r in rates.items() if r >= ls.CUTOFF] == [
        ({"slack_reply_to_thread", "update_thread"}, 1.0)
    ]


def test_difference_interval_and_verdict():
    rows = [(True, True)] * 3 + [(False, True)] + [(True, False)] + [(False, False)] * 3
    assert ls.difference(rows) == pytest.approx(0.75 - 0.25)
    assert ls.difference([(True, True)]) is None
    assert ls.verdict(rows) == "cannot be judged"
    perfect = [(True, True)] * 5 + [(False, False)] * 5
    assert ls.interval(perfect, resamples=200) == (1.0, 1.0)
    assert ls.verdict(perfect) == "informative"
    always = [(True, True)] * 5 + [(True, False)] * 5
    assert ls.verdict(always) == "not shown"


def test_fake_records_are_refused(tmp_path):
    path = tmp_path / "x.jsonl"
    path.write_text(json.dumps({"fake": True, "outcome": "success"}), encoding="utf-8")
    with pytest.raises(ValueError):
        ls.read_trials(path)


def test_read_warnings_of_both_linters(tmp_path):
    def save(linter, data):
        (tmp_path / linter).mkdir()
        (tmp_path / linter / "x.json").write_text(json.dumps(data), encoding="utf-8")

    pair = [{"name": "a"}, {"name": "b"}]
    save("mcp-contrast", {"findings": [{"tools": pair}], "clean": [{"tools": [{"name": "c"}]}]})
    hint = "near-duplicate of 'b' (word-order swap)"
    found = [{"rule": "near-duplicate-names", "hint": hint}, {"rule": "vague-name", "hint": ""}]
    save("mcp-lint", {"tools": [{"name": "a", "findings": found}]})
    assert ls.read_warnings("mcp-contrast", tmp_path) == {"x": {frozenset("ab")}}
    assert ls.read_warnings("mcp-lint", tmp_path) == {"x": {frozenset("ab")}}
