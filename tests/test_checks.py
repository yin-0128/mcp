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
