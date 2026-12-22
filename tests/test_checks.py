from workbench.checks import arguments_ok, changed_paths, check_state, classify
from workbench.tasks import RequiredArgument, StateCheck, Task

BASE = {"next_id": 2, "issues": {"1": {"title": "A", "comments": []}}}


def test_changed_paths():
    after = {"next_id": 3, "issues": {"1": {"title": "A", "comments": ["x"]}, "2": {}}}
    assert changed_paths(BASE, after) == ["issues.1.comments", "issues.2", "next_id"]


def test_check_state_passes_and_flags_side_effects():
    after = {"next_id": 2, "issues": {"1": {"title": "A", "comments": ["Fixed in 2.1"]}}}
    checks = [StateCheck(path="issues.1.comments", op="contains", value="fixed in 2.1")]
    assert check_state(BASE, after, checks) == (True, [])

    after["next_id"] = 3  # an extra issue was created
    ok, failures = check_state(BASE, after, checks)
    assert not ok and failures == ["unexpected change at next_id"]


def test_a_check_on_one_record_does_not_cover_the_others():
    before = {"messages": [{"text": "old", "reactions": []}]}
    checks = [StateCheck(path="messages.1.text", op="contains", value="hi")]
    hi = {"text": "hi", "reactions": []}

    def failures(*messages):
        return check_state(before, {"messages": list(messages)}, checks)[1]

    old = before["messages"][0]
    assert failures(old, hi) == []
    assert failures(old, hi, hi) == ["unexpected change at messages.2"]
    assert failures(old | {"reactions": ["x"]}, hi) == ["unexpected change at messages.0.reactions"]


def test_values_of_odd_types_fail_a_check_without_crashing():
    data = {"l": ["docs", None], "n": None}
    for path in ("l", "n"):
        assert not check_state(data, data, [StateCheck(path=path, op="equals", value=["a", "b"])])[
            0
        ]
        assert not check_state(data, data, [StateCheck(path=path, op="contains", value="x")])[0]
        assert check_state(data, data, [StateCheck(path=path, op="not_contains", value="x")])[0]


def test_line_under_looks_in_one_section():
    def ok(text):
        value = {"heading": "Actions", "line": "- Do it"}
        checks = [StateCheck(path="n", op="line_under", value=value)]
        return check_state({"n": text}, {"n": text}, checks)[0]

    assert ok("# Day\n## Actions\n- Else\n- Do it\n")
    assert ok("## Actions\n### Today\n- Do it\n")
    assert not ok("## Decisions\n- Do it\n## Actions\n- Else\n")
    assert not ok("## Actions\n- Else\n## Notes\n- Do it\n")
    assert not ok("- Do it\n")


def test_check_state_reports_wrong_value():
    after = {"next_id": 2, "issues": {"1": {"title": "B", "comments": []}}}
    ok, failures = check_state(
        BASE, after, [StateCheck(path="issues.1.title", op="equals", value="C")]
    )
    assert not ok and "expected 'C'" in failures[0]


def test_equals_on_lists_ignores_order_and_case():
    data = {"l": ["Bug", "ui"]}
    assert check_state(data, data, [StateCheck(path="l", op="equals", value=["UI", "bug"])])[0]


def test_arguments_ok():
    calls = [{"tool": "s/add", "arguments": {"issue_id": 1, "text": "x"}}]
    assert arguments_ok(calls, [RequiredArgument(tool="s/add", arguments={"issue_id": 1})])
    assert not arguments_ok(calls, [RequiredArgument(tool="s/add", arguments={"issue_id": 2})])


def _task(kind="one_tool"):
    return Task(
        id="t",
        family="f",
        kind=kind,
        prompt="p",
        server="issues",
        initial_state={},
        acceptable_tools=[] if kind == "no_tool" else ["s/good"],
        expected_state=[],
    )


def _classify(task, calls, ok, **kw):
    flags = {"format_error": False, "step_limit": False, "infrastructure_error": False} | kw
    return classify(task, calls, ok, **flags)


def test_classify():
    good, bad = [{"tool": "s/good"}], [{"tool": "s/bad"}]
    assert _classify(_task(), good, True) == "success"
    assert _classify(_task(), [], False) == "no_call"
    assert _classify(_task(), bad, False) == "wrong_tool"
    assert _classify(_task(), good, False) == "wrong_arguments"
    assert _classify(_task(), good, False, step_limit=True) == "step_limit"
    assert _classify(_task(), good, True, format_error=True) == "format_error"
    assert _classify(_task(), good, True, infrastructure_error=True) == "infrastructure_error"
    assert _classify(_task("no_tool"), [], True) == "success"
    assert _classify(_task("no_tool"), good, True) == "unneeded_call"


def test_get_path_handles_keys_that_contain_dots():
    from workbench.checks import get_path

    data = {"files": {"notes/plan.md": {"content": "x"}, "notes": {"a": 1}}, "l": [{"b": 2}]}
    assert get_path(data, "files.notes/plan.md.content") == "x"
    assert get_path(data, "files.notes.a") == 1
    assert get_path(data, "l.0.b") == 2
    assert get_path(data, "files.notes/other.md") is not None  # _MISSING sentinel
    assert get_path(data, "files.notes/other.md") is get_path(data, "nope")


def test_has_line_needs_a_whole_line_in_the_body():
    def ok(text):
        checks = [StateCheck(path="n", op="has_line", value="- Sent it")]
        return check_state({"n": text}, {"n": text}, checks)[0]

    assert ok("# Day\n- Sent it\n")
    assert ok("---\ntag: x\n---\n# Day\n- Sent it")
    assert not ok("---\ntasks: - Sent it\n---\n# Day\n")
    assert not ok("---\ntasks:\n- Sent it\n---\n# Day\n")
    assert not ok("# Day\n- Sent it to Ben\n")


def test_not_contains():
    checks = [StateCheck(path="n", op="not_contains", value="- [ ] Draft")]
    assert check_state({"n": "- [x] Draft"}, {"n": "- [x] Draft"}, checks)[0]
    both = {"n": "- [x] Draft\n- [ ] Draft"}
    assert not check_state(both, both, checks)[0]
    assert not check_state({}, {}, checks)[0]  # a missing note is not a pass
