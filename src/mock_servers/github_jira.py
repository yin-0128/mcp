"""Mock GitHub issues and Jira in one server, serving the copied real tool definitions unchanged.

Tool names, descriptions and input schemas come from `definitions/github/` (the `issues`
toolset) and `definitions/jira/` (11 tools); see their licences. The behaviour behind them is
ours, written to `docs/mock-github-jira.md`. Nothing here talks to a real service.

Both real servers report failures with isError, and so does this mock. Arguments are
checked against the copied schemas first. Features outside the mock (attachments, pull
requests, Jira JQL beyond simple AND/OR clauses) answer with an isError result that says so,
and change nothing.
"""

from __future__ import annotations

import json
import re
from typing import Any

from mcp import types
from mcp.server.lowlevel import Server

from mock_servers.common import InvalidArguments, MockState, make_server, validate_args
from workbench.definitions import tool_definitions

SERVER_NAME = "github-jira"
GITHUB_TOOLS = {t["name"]: t for t in tool_definitions("github")}
JIRA_TOOLS = {t["name"]: t for t in tool_definitions("jira")}
BOT_LOGIN = "mcp-bot"
OPEN_STATUSES = ["Draft", "Backlog", "Todo", "In progress", "In review"]
CLOSING_STATUSES = {"Done": "completed", "Not planned": "not_planned", "Duplicate": "duplicate"}


def server_of(tool_name: str) -> str:
    if tool_name in GITHUB_TOOLS:
        return "github"
    if tool_name in JIRA_TOOLS:
        return "jira"
    raise KeyError(tool_name)


class ToolFailure(Exception):
    """An error the real server would report with isError."""


# ================================================================= GitHub


def _repo(data: dict[str, Any], owner: str | None, repo: str | None) -> dict[str, Any]:
    for r in data["github"]["repos"].values():
        if (r["owner"].casefold(), r["name"].casefold()) == (
            str(owner).casefold(),
            str(repo).casefold(),
        ):
            return r
    raise ToolFailure(f"failed to find repository {owner}/{repo}: 404 Not Found")


def _gh_issue(repo: dict[str, Any], number: Any) -> dict[str, Any]:
    issue = repo["issues"].get(str(int(number))) if number is not None else None
    if issue is None:
        raise ToolFailure(f"failed to get issue {number}: 404 Not Found")
    return issue


def _all_gh_issues(data: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    return [(r, i) for r in data["github"]["repos"].values() for i in r["issues"].values()]


def _gh_view(repo: dict[str, Any], issue: dict[str, Any]) -> dict[str, Any]:
    children = [i for i in repo["issues"].values() if i.get("parent") == issue["number"]]
    return {
        "number": issue["number"],
        "id": issue["id"],
        "title": issue["title"],
        "body": issue["body"],
        "state": issue["state"],
        "state_reason": issue["state_reason"],
        "status": issue["status"],
        "type": issue["type"],
        "labels": issue["labels"],
        "assignees": issue["assignees"],
        "milestone": issue["milestone"],
        "comments": len(issue["comments"]),
        "repository": f"{repo['owner']}/{repo['name']}",
        "has_parent": issue.get("parent") is not None,
        "has_children": bool(children),
    }


def _next_issue_number(repo: dict[str, Any]) -> int:
    return max((int(n) for n in repo["issues"]), default=0) + 1


def _next_issue_id(data: dict[str, Any]) -> int:
    return max((i["id"] for _, i in _all_gh_issues(data)), default=9000) + 1


def _next_comment_id(data: dict[str, Any]) -> int:
    ids = [c["id"] for _, i in _all_gh_issues(data) for c in i["comments"]]
    return max(ids, default=500) + 1


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.casefold()) if len(w) > 2}


def _apply_issue_fields(repo: dict[str, Any], issue: dict[str, Any], items: list[Any]) -> None:
    defs = {f["name"].casefold(): f for f in repo["issue_fields"]}
    for item in items:
        if not isinstance(item, dict) or "field_name" not in item:
            raise ToolFailure("each issue_fields item needs field_name")
        field = defs.get(str(item["field_name"]).casefold())
        if field is None:
            raise ToolFailure(f"unknown issue field {item['field_name']!r}; see list_issue_fields")
        given = [k for k in ("value", "field_option_name") if k in item] + (
            ["delete"] if item.get("delete") else []
        )
        if len(given) != 1:
            raise ToolFailure("give exactly one of value, field_option_name or delete: true")
        if given[0] == "delete":
            issue["fields"].pop(field["name"], None)
        elif given[0] == "field_option_name":
            if item["field_option_name"] not in field.get("options", []):
                raise ToolFailure(
                    f"{item['field_option_name']!r} is not an option of {field['name']}"
                )
            issue["fields"][field["name"]] = item["field_option_name"]
        else:
            issue["fields"][field["name"]] = item["value"]


def _check_type(repo: dict[str, Any], value: Any) -> None:
    if value is not None and value not in [t["name"] for t in repo["issue_types"]]:
        raise ToolFailure(f"issue type {value!r} is not available; see list_issue_types")


def github_call(data: dict[str, Any], name: str, a: dict[str, Any]) -> Any:
    if name == "issue_read":
        repo = _repo(data, a["owner"], a["repo"])
        issue = _gh_issue(repo, a["issue_number"])
        method = a["method"]
        if method == "get":
            return _gh_view(repo, issue)
        if method == "get_comments":
            return issue["comments"]
        if method == "get_sub_issues":
            return [
                _gh_view(repo, i)
                for i in repo["issues"].values()
                if i.get("parent") == issue["number"]
            ]
        if method == "get_parent":
            if issue.get("parent") is None:
                return None
            return _gh_view(repo, _gh_issue(repo, issue["parent"]))
        return [repo["labels"][n] for n in issue["labels"] if n in repo["labels"]]

    if name == "issue_write":
        repo = _repo(data, a["owner"], a["repo"])
        if a["method"] == "create":
            if not a.get("title"):
                raise ToolFailure("missing required parameter: title")
            if a.get("status") and a["status"] not in OPEN_STATUSES:
                raise ToolFailure(f"status must be one of {OPEN_STATUSES} when creating")
            _check_type(repo, a.get("type"))
            parent = a.get("parent_issue_number")
            if parent is not None:
                if a.get("issue_fields"):
                    raise ToolFailure("parent_issue_number cannot be combined with issue_fields")
                if a.get("parent_owner") or a.get("parent_repo"):
                    parent_repo = _repo(data, a.get("parent_owner"), a.get("parent_repo"))
                    if parent_repo is not repo:
                        raise ToolFailure("this mock supports parents in the same repository only")
                _gh_issue(repo, parent)
            number = _next_issue_number(repo)
            issue = {
                "number": number,
                "id": _next_issue_id(data),
                "title": a["title"],
                "body": a.get("body") or "",
                "state": "open",
                "state_reason": None,
                "status": a.get("status") or "Todo",
                "type": a.get("type"),
                "labels": [],
                "assignees": list(a.get("assignees") or []),
                "milestone": a.get("milestone"),
                "parent": int(parent) if parent else None,
                "fields": {},
                "comments": [],
                "reactions": [],
            }
            for label in a.get("labels") or []:
                repo["labels"].setdefault(label, {"name": label, "description": ""})
                issue["labels"].append(label)
            if a.get("issue_fields"):
                _apply_issue_fields(repo, issue, a["issue_fields"])
            repo["issues"][str(number)] = issue
            return _gh_view(repo, issue)
        issue = _gh_issue(repo, a.get("issue_number"))
        for key in ("title", "body", "milestone"):
            if key in a:
                issue[key] = a[key]
        if "assignees" in a:
            issue["assignees"] = list(a["assignees"])
        if "labels" in a:
            for label in a["labels"]:
                repo["labels"].setdefault(label, {"name": label, "description": ""})
            issue["labels"] = list(a["labels"])
        if "type" in a:
            _check_type(repo, a["type"])
            issue["type"] = a["type"]
        if "status" in a:
            raise ToolFailure("status can only be set on create; use update_issue_status")
        if a.get("issue_fields"):
            _apply_issue_fields(repo, issue, a["issue_fields"])
        if "state" in a and a["state"] != issue["state"]:
            if a["state"] == "closed":
                reason = a.get("state_reason") or "completed"
                if reason == "duplicate":
                    if a.get("duplicate_of") is None:
                        raise ToolFailure("duplicate_of is required when state_reason is duplicate")
                    _gh_issue(repo, a["duplicate_of"])
                    issue["duplicate_of"] = int(a["duplicate_of"])
                issue["state"], issue["state_reason"] = "closed", reason
            else:
                issue["state"], issue["state_reason"] = "open", None
        return _gh_view(repo, issue)

    if name == "add_issue_comment":
        repo = _repo(data, a["owner"], a["repo"])
        issue = _gh_issue(repo, a["issue_number"])
        if not a.get("body") and not a.get("reaction"):
            raise ToolFailure("at least one of body or reaction is required")
        result: dict[str, Any] = {}
        if a.get("reaction"):
            if a.get("comment_id") is not None:
                target = next((c for c in issue["comments"] if c["id"] == a["comment_id"]), None)
                if target is None:
                    raise ToolFailure(f"comment {a['comment_id']} not found on this issue")
                target["reactions"].append(a["reaction"])
            else:
                issue["reactions"].append(a["reaction"])
            result["reaction"] = a["reaction"]
        if a.get("body"):
            comment = {
                "id": _next_comment_id(data),
                "user": BOT_LOGIN,
                "body": a["body"],
                "reactions": [],
            }
            issue["comments"].append(comment)
            result["comment"] = comment
        return result

    if name == "update_issue_comment":
        repo = _repo(data, a["owner"], a["repo"])
        for issue in repo["issues"].values():
            for comment in issue["comments"]:
                if comment["id"] == a["comment_id"]:
                    comment["body"] = a["body"]
                    return comment
        raise ToolFailure(f"failed to update comment {a['comment_id']}: 404 Not Found")

    if name == "update_issue_status":
        repo = _repo(data, a["owner"], a["repo"])
        issue = _gh_issue(repo, a["issue_number"])
        status = a["status"]
        if status == "Duplicate":
            if a.get("duplicate_of") is None:
                raise ToolFailure("duplicate_of is required for Duplicate")
            _gh_issue(repo, a["duplicate_of"])
            issue["duplicate_of"] = int(a["duplicate_of"])
        issue["status"] = status
        if status in CLOSING_STATUSES:
            issue["state"], issue["state_reason"] = "closed", CLOSING_STATUSES[status]
        else:
            issue["state"], issue["state_reason"] = "open", None
        return _gh_view(repo, issue)

    if name == "sub_issue_write":
        repo = _repo(data, a["owner"], a["repo"])
        parent = _gh_issue(repo, a["issue_number"])
        child = next((i for i in repo["issues"].values() if i["id"] == a["sub_issue_id"]), None)
        if child is None:
            raise ToolFailure(f"no issue with id {a['sub_issue_id']} (ids are not issue numbers)")
        method = a["method"]
        if method == "add":
            if child.get("parent") not in (None, parent["number"]) and not a.get("replace_parent"):
                raise ToolFailure("issue already has a parent; set replace_parent to move it")
            child["parent"] = parent["number"]
        elif method == "remove":
            if child.get("parent") != parent["number"]:
                raise ToolFailure("that issue is not a sub-issue of this parent")
            child["parent"] = None
        elif method == "reprioritize":
            raise ToolFailure("reprioritize is not supported by this mock")
        else:
            raise ToolFailure(f"unknown method {method!r}")
        return _gh_view(repo, parent)

    if name == "list_issues":
        repo = _repo(data, a["owner"], a["repo"])
        issues = list(repo["issues"].values())
        if a.get("state"):
            issues = [i for i in issues if i["state"] == a["state"].lower()]
        if a.get("labels"):
            issues = [i for i in issues if all(lb in i["labels"] for lb in a["labels"])]
        if a.get("orderBy") == "COMMENTS":
            issues.sort(key=lambda i: len(i["comments"]))
        if a.get("direction") == "DESC":
            issues.reverse()
        per_page = int(a.get("perPage") or 30)
        return {
            "issues": [_gh_view(repo, i) for i in issues[:per_page]],
            "pageInfo": {"hasNextPage": len(issues) > per_page, "endCursor": None},
            "totalCount": len(issues),
        }

    if name == "search_issues":
        query = a["query"]
        status = re.search(r'status:"([^"]+)"|status:(\S+)', query)
        wanted_status = (status.group(1) or status.group(2)) if status else None
        is_state = re.search(r"\bis:(open|closed)\b", query)
        label = re.search(r'label:"([^"]+)"|label:(\S+)', query)
        repo_q = re.search(r"\brepo:(\S+)/(\S+)", query)
        words = _words(re.sub(r'\w+:("[^"]*"|\S+)', " ", query))
        found = []
        for repo, issue in _all_gh_issues(data):
            if a.get("owner") and a.get("repo") and repo is not _repo(data, a["owner"], a["repo"]):
                continue
            if repo_q and (repo["owner"], repo["name"]) != repo_q.groups():
                continue
            if wanted_status and issue["status"].casefold() != wanted_status.casefold():
                continue
            if is_state and issue["state"] != is_state.group(1):
                continue
            if label and (label.group(1) or label.group(2)) not in issue["labels"]:
                continue
            text = " ".join(
                [issue["title"], issue["body"], *(c["body"] for c in issue["comments"])]
            )
            score = len(words & _words(text))
            if score or not words:
                found.append((score, repo, issue))
        found.sort(key=lambda f: (-f[0], f[2]["number"]))
        per_page = int(a.get("perPage") or 30)
        return {
            "total_count": len(found),
            "items": [_gh_view(r, i) for _, r, i in found[:per_page]],
        }

    if name == "get_label":
        repo = _repo(data, a["owner"], a["repo"])
        label = repo["labels"].get(a["name"])
        if label is None:
            raise ToolFailure(f"label {a['name']!r} not found: 404 Not Found")
        return label

    if name == "list_issue_types":
        if a.get("repo"):
            return _repo(data, a["owner"], a["repo"])["issue_types"]
        repos = [
            r
            for r in data["github"]["repos"].values()
            if r["owner"].casefold() == a["owner"].casefold()
        ]
        if not repos:
            raise ToolFailure(f"organization {a['owner']} not found: 404 Not Found")
        return repos[0]["issue_types"]

    if name == "list_issue_fields":
        if a.get("repo"):
            return _repo(data, a["owner"], a["repo"])["issue_fields"]
        repos = [
            r
            for r in data["github"]["repos"].values()
            if r["owner"].casefold() == a["owner"].casefold()
        ]
        if not repos:
            raise ToolFailure(f"organization {a['owner']} not found: 404 Not Found")
        return repos[0]["issue_fields"]

    raise ToolFailure(f"Unknown tool: {name}")


# ================================================================= Jira

# A quoted JQL value: single or double quotes, with backslash escapes, as in real Jira.
QUOTED = r""""(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'"""
JQL_CLAUSE = re.compile(
    r"^\s*(?P<field>[\w.]+)\s*(?P<op>!=|=|~|not\s+in|in)\s*"
    rf"(?P<value>{QUOTED}|\([^)]*\)|\S+)\s*$",
    re.I,
)
# Common words that Jira's text search ignores.
STOP_WORDS = {"and", "are", "but", "for", "into", "not", "such", "that", "the", "their"} | {
    "then",
    "there",
    "these",
    "they",
    "this",
    "was",
    "will",
    "with",
}


def _stem(word: str) -> str:
    """Cut common endings, so "failing" matches "fail" (Jira's text search stems words too)."""
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and not word.endswith("ss") and len(word) - len(ending) >= 3:
            word = word[: -len(ending)]
            break
    return word.removesuffix("e")


def _stems(text: str) -> set[str]:
    return {_stem(w) for w in _words(text) - STOP_WORDS}


def _mask_quotes(jql: str) -> str:
    """Blank out quoted values, keeping positions, so words inside them are not operators."""
    return re.sub(QUOTED, lambda m: "_" * len(m[0]), jql)


def _split_jql(jql: str, operator: str) -> list[str]:
    parts, start = [], 0
    for m in re.finditer(rf"\s+{operator}\s+", _mask_quotes(jql), re.I):
        parts.append(jql[start : m.start()])
        start = m.end()
    return [*parts, jql[start:]]


def _unquote(v: str) -> str:
    v = v.strip()
    return v[1:-1] if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def _jira_issue(data: dict[str, Any], key: str) -> dict[str, Any]:
    issue = data["jira"]["issues"].get(str(key).upper())
    if issue is None:
        raise ToolFailure(f"Issue {key} does not exist or you do not have permission to see it.")
    return issue


def _jira_user(data: dict[str, Any], ident: Any) -> dict[str, Any]:
    text = str(ident).removeprefix("accountid:").casefold()
    for u in data["jira"]["users"].values():
        if text in (
            u["account_id"].casefold(),
            u["email"].casefold(),
            u["display_name"].casefold(),
        ):
            return u
    raise ToolFailure(f"No Jira user found for {ident!r}")


def _jira_view(data: dict[str, Any], issue: dict[str, Any], comment_limit: int = 10) -> dict:
    users = data["jira"]["users"]
    assignee = users.get(issue["assignee"]) if issue["assignee"] else None
    view = {
        "key": issue["key"],
        "summary": issue["summary"],
        "description": issue["description"],
        "status": {"name": issue["status"]},
        "issue_type": {"name": issue["issue_type"]},
        "priority": {"name": issue["priority"]},
        "assignee": {"display_name": assignee["display_name"], "email": assignee["email"]}
        if assignee
        else None,
        "labels": issue["labels"],
        "components": issue["components"],
        "parent": issue["parent"],
        "resolution": issue["resolution"],
    }
    if comment_limit:
        view["comments"] = issue["comments"][-comment_limit:]
    return view


def _jira_text(issue: dict[str, Any]) -> str:
    return " ".join(
        [issue["summary"], issue["description"] or "", *(c["body"] for c in issue["comments"])]
    )


def _jql_match(data: dict[str, Any], issue: dict[str, Any], clause: str) -> bool:
    m = JQL_CLAUSE.match(clause)
    if not m:
        raise ToolFailure(
            f"Error in the JQL Query: cannot parse {clause.strip()!r} "
            "(this mock supports field = value, !=, ~, in, not in, AND, OR)"
        )
    field, op, raw = m["field"].lower(), re.sub(r"\s+", " ", m["op"].lower()), m["value"]
    values = (
        [_unquote(v) for v in raw.strip("()").split(",")]
        if op in ("in", "not in")
        else [_unquote(raw)]
    )
    users = data["jira"]["users"]
    actual: dict[str, Any] = {
        "project": issue["project"],
        "key": issue["key"],
        "issuekey": issue["key"],
        "status": issue["status"],
        "issuetype": issue["issue_type"],
        "type": issue["issue_type"],
        "priority": issue["priority"],
        "parent": issue["parent"],
        "assignee": users[issue["assignee"]]["display_name"] if issue["assignee"] else None,
        "summary": issue["summary"],
        "description": issue["description"] or "",
        "text": _jira_text(issue),
        "labels": issue["labels"],
    }
    if field not in actual:
        raise ToolFailure(f"Field '{m['field']}' does not exist or this mock does not support it.")
    value = actual[field]
    if op == "~":
        return _stems(values[0]) <= _stems(value if isinstance(value, str) else " ".join(value))
    if field == "assignee" and values[0].lower() in ("empty", "null"):
        hit = value is None
    elif isinstance(value, list):
        hit = any(v.casefold() in (x.casefold() for x in value) for v in values)
    else:
        hit = value is not None and str(value).casefold() in (v.casefold() for v in values)
    if field == "assignee" and not hit and value is not None:
        user = next(u for u in users.values() if u["display_name"] == value)
        hit = any(
            v.casefold() in (user["email"].casefold(), user["account_id"].casefold())
            for v in values
        )
    return not hit if op in ("!=", "not in") else hit


def jira_search(data: dict[str, Any], jql: str) -> list[dict[str, Any]]:
    masked = _mask_quotes(jql)
    if "(" in re.sub(r"\b(?:not\s+)?in\s*\([^)]*\)", "", masked, flags=re.I):
        raise ToolFailure(
            "Error in the JQL Query: this mock does not support parentheses except after IN"
        )
    order = re.search(r"\border\s+by\b", masked, re.I)
    body = jql[: order.start()] if order else jql
    groups = [g for g in _split_jql(body, "OR") if g.strip()]
    issues = list(data["jira"]["issues"].values())
    if not groups:
        return issues
    return [
        i
        for i in issues
        if any(all(_jql_match(data, i, c) for c in _split_jql(g, "AND")) for g in groups)
    ]


def _json_arg(value: Any, name: str) -> dict[str, Any]:
    if value in (None, ""):
        return {}
    try:
        parsed = json.loads(value) if isinstance(value, str) else value
    except json.JSONDecodeError as exc:
        raise ToolFailure(f"Invalid JSON in {name}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ToolFailure(f"{name} must be a JSON object")
    return parsed


def _set_jira_fields(data: dict[str, Any], issue: dict[str, Any], fields: dict[str, Any]) -> None:
    for key, value in fields.items():
        if key in ("summary", "description"):
            issue[key] = value
        elif key == "assignee":
            issue["assignee"] = None if value is None else _jira_user(data, value)["account_id"]
        elif key == "priority":
            name = value.get("name") if isinstance(value, dict) else value
            if name not in data["jira"]["priorities"]:
                raise ToolFailure(f"Priority {name!r} does not exist")
            issue["priority"] = name
        elif key == "labels":
            # As the real server: a list, or comma-separated text; other shapes are skipped.
            if isinstance(value, str):
                issue["labels"] = [v.strip() for v in value.split(",") if v.strip()]
            elif value is None or (
                isinstance(value, list) and all(isinstance(v, str) for v in value)
            ):
                issue["labels"] = list(value or [])
        elif key in ("parent", "epicKey", "epic_link"):
            parent = value.get("key") if isinstance(value, dict) else value
            if parent is not None:
                _jira_issue(data, parent)
            issue["parent"] = parent
        elif key == "components":
            if value is None or isinstance(value, list):
                names = [c.get("name") if isinstance(c, dict) else c for c in value or []]
                if not all(isinstance(n, str) for n in names):
                    raise ToolFailure("Each component needs a name")
                issue["components"] = names
        elif key == "resolution":
            issue["resolution"] = value.get("name") if isinstance(value, dict) else value
        elif key.startswith("customfield_"):
            issue["custom"][key] = value
        else:
            raise ToolFailure(f"Field {key!r} is not supported by this mock")


def _transition(data: dict[str, Any], issue: dict[str, Any], ident: str) -> None:
    available = _transitions_for(data, issue)
    match = next(
        (t for t in available if ident == t["id"] or ident.casefold() == t["name"].casefold()), None
    )
    if match is None:
        names = ", ".join(f"{t['id']} ({t['name']})" for t in available)
        raise ToolFailure(
            f"Transition {ident!r} is not available for {issue['key']}. Available: {names}"
        )
    issue["status"] = match["to"]


def _transitions_for(data: dict[str, Any], issue: dict[str, Any]) -> list[dict[str, Any]]:
    return [t for t in data["jira"]["transitions"] if t["to"] != issue["status"]]


def _add_jira_comment(data: dict[str, Any], issue: dict[str, Any], body: str) -> dict:
    ids = [int(c["id"]) for i in data["jira"]["issues"].values() for c in i["comments"]]
    comment = {"id": str(max(ids, default=10000) + 1), "author": "MCP Bot", "body": body}
    issue["comments"].append(comment)
    return comment


def _unsupported(a: dict[str, Any], *names: str) -> None:
    for n in names:
        if a.get(n) not in (None, "", False):
            raise ToolFailure(f"{n} is not supported by this mock")


def jira_call(data: dict[str, Any], name: str, a: dict[str, Any]) -> Any:
    jira = data["jira"]
    name = name.removeprefix("jira_")
    if name == "get_issue":
        return _jira_view(data, _jira_issue(data, a["issue_key"]), a["comment_limit"] or 0)
    if name == "search":
        found = jira_search(data, a["jql"])
        if a.get("projects_filter"):
            keep = {p.strip().upper() for p in a["projects_filter"].split(",")}
            found = [i for i in found if i["project"] in keep]
        page = found[a["start_at"] : a["start_at"] + min(a["limit"], 50)]
        return {
            "total": len(found),
            "start_at": a["start_at"],
            "max_results": a["limit"],
            "issues": [_jira_view(data, i, 0) for i in page],
        }
    if name == "get_project_issues":
        project = jira["projects"].get(a["project_key"])
        if project is None:
            raise ToolFailure(f"Project {a['project_key']} does not exist")
        found = [i for i in jira["issues"].values() if i["project"] == project["key"]]
        page = found[a["start_at"] : a["start_at"] + a["limit"]]
        return {
            "total": len(found),
            "start_at": a["start_at"],
            "max_results": a["limit"],
            "issues": [_jira_view(data, i, 0) for i in page],
        }
    if name == "get_project_issue_types":
        project = jira["projects"].get(a["project_key"])
        if project is None:
            raise ToolFailure(f"Project {a['project_key']} does not exist")
        return [{"name": t} for t in project["issue_types"]]
    if name == "search_fields":
        word = (a["keyword"] or "").casefold()
        fields = [
            f for f in jira["fields"] if word in f["id"].casefold() or word in f["name"].casefold()
        ]
        return fields[: a["limit"]]
    if name == "get_transitions":
        issue = _jira_issue(data, a["issue_key"])
        return [
            {"id": t["id"], "name": t["name"], "to_status": t["to"]}
            for t in _transitions_for(data, issue)
        ]
    if name == "create_issue":
        project = jira["projects"].get(a["project_key"])
        if project is None:
            raise ToolFailure(f"Project {a['project_key']} does not exist")
        if a["issue_type"] not in project["issue_types"]:
            raise ToolFailure(
                f"Issue type {a['issue_type']!r} is not valid for project "
                f"{project['key']}. Valid: {', '.join(project['issue_types'])}"
            )
        numbers = [
            int(k.split("-")[1])
            for k, i in jira["issues"].items()
            if i["project"] == project["key"]
        ]
        key = f"{project['key']}-{max(numbers, default=0) + 1}"
        issue = {
            "key": key,
            "project": project["key"],
            "summary": a["summary"],
            "description": a.get("description"),
            "issue_type": a["issue_type"],
            "status": "To Do",
            "priority": "Medium",
            "assignee": None,
            "labels": [],
            "components": [],
            "parent": None,
            "resolution": None,
            "custom": {},
            "comments": [],
            "worklogs": [],
        }
        if a.get("assignee"):
            issue["assignee"] = _jira_user(data, a["assignee"])["account_id"]
        if a.get("components"):
            issue["components"] = [c.strip() for c in a["components"].split(",") if c.strip()]
        _set_jira_fields(data, issue, _json_arg(a.get("additional_fields"), "additional_fields"))
        jira["issues"][key] = issue
        return {"message": "Issue created successfully", "issue": _jira_view(data, issue, 0)}
    if name == "update_issue":
        _unsupported(a, "attachments", "attachments_base64", "comment_visibility")
        issue = _jira_issue(data, a["issue_key"])
        _set_jira_fields(data, issue, _json_arg(a.get("fields"), "fields"))
        _set_jira_fields(data, issue, _json_arg(a.get("additional_fields"), "additional_fields"))
        if a.get("components"):
            issue["components"] = [c.strip() for c in a["components"].split(",") if c.strip()]
        if a.get("transition"):
            _transition(data, issue, a["transition"])
        if a.get("comment"):
            _add_jira_comment(data, issue, a["comment"])
        if a.get("worklog"):
            issue["worklogs"].append(
                {"time_spent": a["worklog"], "started": a.get("worklog_started")}
            )
        return {"message": "Issue updated successfully", "issue": _jira_view(data, issue)}
    if name == "add_comment":
        _unsupported(a, "visibility", "public")
        issue = _jira_issue(data, a["issue_key"])
        return _add_jira_comment(data, issue, a["body"])
    if name == "edit_comment":
        _unsupported(a, "visibility")
        issue = _jira_issue(data, a["issue_key"])
        comment = next((c for c in issue["comments"] if c["id"] == a["comment_id"]), None)
        if comment is None:
            raise ToolFailure(f"Comment {a['comment_id']} not found on {issue['key']}")
        comment["body"] = a["body"]
        return comment
    if name == "transition_issue":
        _unsupported(a, "update_data")
        issue = _jira_issue(data, a["issue_key"])
        _set_jira_fields(data, issue, _json_arg(a.get("fields"), "fields"))
        _transition(data, issue, a["transition_id"])
        if a.get("comment"):
            _add_jira_comment(data, issue, a["comment"])
        return {
            "message": f"Issue {issue['key']} transitioned to {issue['status']}",
            "issue": _jira_view(data, issue, 0),
        }
    raise ToolFailure(f"Unknown tool: jira_{name}")


# ================================================================= server


def _result(value: Any, is_error: bool = False) -> types.CallToolResult:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)], is_error=is_error
    )


DEFINITIONS: list[dict[str, Any]] = [*GITHUB_TOOLS.values(), *JIRA_TOOLS.values()]

_BY_NAME = {t["name"]: t for t in DEFINITIONS}


def handle(state: MockState, name: str, args: dict[str, Any]) -> types.CallToolResult:
    """Answer one tool call, as the server does. Used by `build_server` and by
    `mock_servers.planted`, which wraps this server."""
    tool = _BY_NAME.get(name)
    if tool is None:
        return _result(f"Unknown tool: {name}", is_error=True)
    # Work on a copy so a failed call never leaves a half-applied change.
    draft = json.loads(json.dumps(state.data))
    try:
        args = validate_args(tool["input_schema"], dict(args))
        handler = github_call if name in GITHUB_TOOLS else jira_call
        result = handler(draft, name, args)
    except (InvalidArguments, ToolFailure) as exc:
        return _result(str(exc), is_error=True)
    except Exception as exc:
        state.internal_errors.append(f"{name}: {exc!r}")
        return _result("internal mock error", is_error=True)
    state.data.clear()
    state.data.update(draft)
    return _result("null" if result is None else result)


def build_server(state: MockState) -> Server:
    return make_server(SERVER_NAME, DEFINITIONS, lambda name, args: handle(state, name, args))


# ================================================================= sample world (invented)

SAMPLE_DATA: dict[str, Any] = {
    "github": {
        "repos": {
            "northwind/web-app": {
                "owner": "northwind",
                "name": "web-app",
                "labels": {
                    "bug": {"name": "bug", "description": "Something isn't working"},
                    "enhancement": {"name": "enhancement", "description": "New feature or request"},
                    "docs": {"name": "docs", "description": "Documentation"},
                },
                "issue_types": [
                    {"name": "Bug", "description": "An unexpected problem or behavior"},
                    {"name": "Feature", "description": "A request, idea, or new functionality"},
                    {"name": "Task", "description": "A specific piece of work"},
                ],
                "issue_fields": [
                    {"name": "Priority", "type": "single_select", "options": ["P0", "P1", "P2"]},
                    {"name": "Estimate", "type": "number"},
                ],
                "issues": {
                    "41": {
                        "number": 41,
                        "id": 9001,
                        "title": "Checkout button unresponsive on Safari",
                        "body": "Clicking Pay does nothing on Safari 17.",
                        "state": "open",
                        "state_reason": None,
                        "status": "In progress",
                        "type": "Bug",
                        "labels": ["bug"],
                        "assignees": ["ben-okafor"],
                        "milestone": None,
                        "parent": None,
                        "fields": {"Priority": "P1"},
                        "reactions": [],
                        "comments": [
                            {
                                "id": 501,
                                "user": "dana-k",
                                "reactions": [],
                                "body": "Reproduced on Safari 17.2.",
                            }
                        ],
                    },
                    "42": {
                        "number": 42,
                        "id": 9002,
                        "title": "Add dark mode toggle",
                        "body": "Users want a dark theme in settings.",
                        "state": "open",
                        "state_reason": None,
                        "status": "Todo",
                        "type": "Feature",
                        "labels": ["enhancement"],
                        "assignees": [],
                        "milestone": None,
                        "parent": None,
                        "fields": {},
                        "reactions": [],
                        "comments": [],
                    },
                    "43": {
                        "number": 43,
                        "id": 9003,
                        "title": "Update API docs for v2",
                        "body": "Document the new pagination parameters.",
                        "state": "closed",
                        "state_reason": "completed",
                        "status": "Done",
                        "type": "Task",
                        "labels": ["docs"],
                        "assignees": ["chen-wei"],
                        "milestone": None,
                        "parent": None,
                        "fields": {},
                        "reactions": [],
                        "comments": [],
                    },
                    "44": {
                        "number": 44,
                        "id": 9004,
                        "title": "Dark mode: settings page colours",
                        "body": "Pick colours for the settings page in dark mode.",
                        "state": "open",
                        "state_reason": None,
                        "status": "Backlog",
                        "type": "Task",
                        "labels": [],
                        "assignees": [],
                        "milestone": None,
                        "parent": 42,
                        "fields": {},
                        "reactions": [],
                        "comments": [],
                    },
                },
            }
        }
    },
    "jira": {
        "users": {
            "acc-amira": {
                "account_id": "acc-amira",
                "display_name": "Amira Haddad",
                "email": "amira@northwind.example",
            },
            "acc-ben": {
                "account_id": "acc-ben",
                "display_name": "Ben Okafor",
                "email": "ben@northwind.example",
            },
            "acc-eli": {
                "account_id": "acc-eli",
                "display_name": "Eli Moreno",
                "email": "eli@northwind.example",
            },
        },
        "projects": {
            "OPS": {
                "key": "OPS",
                "name": "Operations",
                "issue_types": ["Task", "Bug", "Story", "Epic", "Subtask"],
            },
            "PAY": {
                "key": "PAY",
                "name": "Payments",
                "issue_types": ["Task", "Bug", "Story", "Epic", "Subtask"],
            },
        },
        "priorities": ["Highest", "High", "Medium", "Low", "Lowest"],
        "transitions": [
            {"id": "11", "name": "To Do", "to": "To Do"},
            {"id": "21", "name": "In Progress", "to": "In Progress"},
            {"id": "31", "name": "In Review", "to": "In Review"},
            {"id": "41", "name": "Done", "to": "Done"},
        ],
        "fields": [
            {"id": "summary", "name": "Summary", "custom": False},
            {"id": "description", "name": "Description", "custom": False},
            {"id": "status", "name": "Status", "custom": False},
            {"id": "assignee", "name": "Assignee", "custom": False},
            {"id": "priority", "name": "Priority", "custom": False},
            {"id": "labels", "name": "Labels", "custom": False},
            {"id": "components", "name": "Component/s", "custom": False},
            {"id": "issuetype", "name": "Issue Type", "custom": False},
            {"id": "customfield_10014", "name": "Epic Link", "custom": True},
            {"id": "customfield_10016", "name": "Story Points", "custom": True},
        ],
        "issues": {
            "OPS-7": {
                "key": "OPS-7",
                "project": "OPS",
                "summary": "Rotate TLS certificates on the load balancer",
                "description": "Certificates expire on 15 January.",
                "issue_type": "Task",
                "status": "To Do",
                "priority": "High",
                "assignee": "acc-eli",
                "labels": ["security"],
                "components": [],
                "parent": None,
                "resolution": None,
                "custom": {},
                "worklogs": [],
                "comments": [
                    {
                        "id": "10001",
                        "author": "Amira Haddad",
                        "body": "Please do this before the holidays.",
                    }
                ],
            },
            "OPS-8": {
                "key": "OPS-8",
                "project": "OPS",
                "summary": "Checkout latency alerts are too noisy",
                "description": "The p95 alert fires several times a day.",
                "issue_type": "Bug",
                "status": "In Progress",
                "priority": "Medium",
                "assignee": "acc-ben",
                "labels": ["alerts"],
                "components": [],
                "parent": None,
                "resolution": None,
                "custom": {},
                "worklogs": [],
                "comments": [],
            },
            "PAY-3": {
                "key": "PAY-3",
                "project": "PAY",
                "summary": "Refunds fail for partial captures",
                "description": "Partial refunds return an error from the gateway.",
                "issue_type": "Bug",
                "status": "To Do",
                "priority": "High",
                "assignee": None,
                "labels": [],
                "components": [],
                "parent": None,
                "resolution": None,
                "custom": {},
                "worklogs": [],
                "comments": [
                    {"id": "10002", "author": "Ben Okafor", "body": "Seen on 3 orders this week."}
                ],
            },
        },
    },
}
