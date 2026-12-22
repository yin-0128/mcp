"""Final-state checks, argument checks and outcome labels. All decided in code, no judge."""

from __future__ import annotations

import re
from typing import Any

from workbench.tasks import RequiredArgument, StateCheck, Task

_MISSING = object()


def get_path(data: Any, path: str) -> Any:
    """Follow a dotted path. A dict key may itself contain dots (file names such as
    `notes/plan.md`): at each step the longest key matching the rest of the path wins."""
    node, rest = data, path
    while rest:
        if isinstance(node, dict):
            keys = [k for k in node if rest == str(k) or rest.startswith(f"{k}.")]
            if not keys:
                return _MISSING
            key = max(keys, key=lambda k: len(str(k)))
            node, rest = node[key], rest[len(str(key)) + 1 :]
        elif isinstance(node, list):
            part, _, rest = rest.partition(".")
            if not (part.isdigit() and int(part) < len(node)):
                return _MISSING
            node = node[int(part)]
        else:
            return _MISSING
    return node


def changed_paths(before: Any, after: Any, prefix: str = "") -> list[str]:
    """Paths whose value differs. A dict key added or removed is reported at that key, and a
    record (dict) added to or removed from a list at its index. Lists of plain values, such as
    labels, are compared as a whole."""
    if isinstance(before, dict) and isinstance(after, dict):
        out: list[str] = []
        for key in sorted(set(before) | set(after), key=str):
            path = f"{prefix}.{key}" if prefix else str(key)
            if key not in before or key not in after:
                out.append(path)
            else:
                out.extend(changed_paths(before[key], after[key], path))
        return out
    if (
        isinstance(before, list)
        and isinstance(after, list)
        and all(isinstance(x, dict) for x in [*before, *after])
    ):
        return changed_paths(
            {str(i): x for i, x in enumerate(before)},
            {str(i): x for i, x in enumerate(after)},
            prefix,
        )
    return [] if before == after else [prefix]


def _norm(value: Any) -> Any:
    return value.strip().casefold() if isinstance(value, str) else value


def _has(whole: Any, part: Any) -> bool:
    """`part` inside `whole`, for text only. Models also write other values, such as null."""
    return isinstance(whole, str) and _norm(part) in _norm(whole)


def _sorted(values: list[Any]) -> list[Any]:
    return sorted(map(_norm, values), key=repr)  # repr: the values may be of mixed types


def _lines_under(text: str, heading: str) -> list[str]:
    """The body lines of one section, up to the next heading of the same or a higher level."""
    level, out = 0, []
    for line in _body_lines(text):
        m = re.match(r"(#{1,6})\s+(.*)", line)
        if m and level and len(m[1]) <= level:
            break
        if m and not level and _norm(m[2]) == _norm(heading):
            level = len(m[1])
        elif level:
            out.append(line)
    return out


def _body_lines(text: str) -> list[str]:
    """The lines of a note, without a frontmatter block at the top."""
    return re.sub(r"\A---\n.*?^---$", "", text, flags=re.S | re.M).splitlines()


def _check_one(data: Any, check: StateCheck) -> str | None:
    actual = get_path(data, check.path)
    if check.op == "absent":
        return None if actual is _MISSING else f"{check.path} should be absent"
    if actual is _MISSING:
        return f"{check.path} is missing"
    if check.op == "exists":
        return None
    if check.op == "equals":
        if _norm(actual) == _norm(check.value):
            return None
        if (
            isinstance(actual, list)
            and isinstance(check.value, list)
            and _sorted(actual) == _sorted(check.value)
        ):
            return None
        return f"{check.path} is {actual!r}, expected {check.value!r}"
    if check.op == "contains":
        parts = actual if isinstance(actual, list) else [actual]
        if any(_has(x, check.value) for x in parts):
            return None
        return f"{check.path} is {actual!r}, should contain {check.value!r}"
    if check.op == "not_contains":
        parts = actual if isinstance(actual, list) else [actual]
        if any(_has(x, check.value) for x in parts):
            return f"{check.path} is {actual!r}, should not contain {check.value!r}"
        return None
    if check.op == "has_line":
        # A whole line of the note's body: text inside a frontmatter field does not count.
        if _norm(check.value) in map(_norm, _body_lines(actual)):
            return None
        return f"{check.path} is {actual!r}, should have the line {check.value!r}"
    if check.op == "line_under":
        heading, line = check.value["heading"], check.value["line"]
        if _norm(line) in map(_norm, _lines_under(actual, heading)):
            return None
        return f"{check.path} is {actual!r}, should have {line!r} under {heading!r}"
    raise ValueError(check.op)


def _covered(path: str, checks: list[StateCheck]) -> bool:
    # A change is expected if a check looks at that path, inside it, or above it.
    for c in checks:
        if c.path == path or c.path.startswith(path + ".") or path.startswith(c.path + "."):
            return True
    return False


def check_state(
    initial: dict[str, Any],
    final: dict[str, Any],
    checks: list[StateCheck],
    volatile: tuple[str, ...] = (),
) -> tuple[bool, list[str]]:
    """Every check must hold, and nothing outside the checked paths may change.

    The second rule catches side effects such as an extra issue or a comment on the wrong
    issue, which a list of positive checks alone would miss. `volatile` names paths a mock
    updates as bookkeeping on any write (such as modification times); changes under them
    are not counted, because the write itself shows up elsewhere.
    """
    failures = [msg for c in checks if (msg := _check_one(final, c))]
    for path in changed_paths(initial, final):
        if any(path == v or path.startswith(v + ".") for v in volatile):
            continue
        if not _covered(path, checks):
            failures.append(f"unexpected change at {path}")
    return not failures, failures


def arguments_ok(calls: list[dict[str, Any]], required: list[RequiredArgument]) -> bool:
    for req in required:
        if not any(
            call["tool"] == req.tool
            and all(_norm(call["arguments"].get(k)) == _norm(v) for k, v in req.arguments.items())
            for call in calls
        ):
            return False
    return True


def classify(
    task: Task,
    calls: list[dict[str, Any]],
    final_state_ok: bool,
    *,
    format_error: bool,
    step_limit: bool,
    infrastructure_error: bool,
) -> str:
    if infrastructure_error:
        return "infrastructure_error"
    if format_error:
        return "format_error"
    if task.kind == "no_tool":
        if calls:
            return "unneeded_call"
        return "success" if final_state_ok else "wrong_arguments"
    if final_state_ok:
        return "success"
    if not calls:
        return "no_call"
    if any(call["tool"] not in task.acceptable_tools for call in calls):
        return "wrong_tool"
    if step_limit:
        return "step_limit"
    return "wrong_arguments"
