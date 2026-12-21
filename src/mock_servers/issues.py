"""Mock issue tracker: our own tool definitions and fake data, rebuilt for every trial.

Nothing here talks to a real service. Tool descriptions are written by us, so there is no
licence question for this server.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Callable
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mock_servers.common import MockState

__all__ = ["SERVER_NAME", "MockState", "build_server"]

SERVER_NAME = "issues"


def _guard(state: MockState, fn: Callable[..., Any]) -> Callable[..., Any]:
    # A ToolError is an expected answer to a bad request (the model's problem). Anything else
    # is a bug in this mock, which must surface as an infrastructure error, not a model failure.
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return fn(*args, **kwargs)
        except ToolError:
            raise
        except Exception as exc:
            state.internal_errors.append(f"{fn.__name__}: {exc!r}")
            raise

    return wrapper


def _issue(state: MockState, issue_id: int) -> dict[str, Any]:
    issue = state.data["issues"].get(str(issue_id))
    if issue is None:
        raise ToolError(f"Issue {issue_id} not found")
    return issue


def build_server(state: MockState) -> MCPServer:
    server = MCPServer(SERVER_NAME, version="0.1.0", log_level="WARNING")

    def search_issues(query: str, status: Literal["open", "closed", "all"] = "open") -> dict:
        """Search issues in the project's issue tracker by words in the title or body.

        Returns matching issues with their id, title and status.
        """
        # Best match first; an issue needs only one of the words. The list is wrapped so that
        # no match reads as an empty list: a bare empty list reaches the model as blank text.
        words = set(re.findall(r"\w{3,}", query.lower()))
        scored = []
        for issue in state.data["issues"].values():
            if status != "all" and issue["status"] != status:
                continue
            text = set(re.findall(r"\w{3,}", f"{issue['title']} {issue['body']}".lower()))
            score = len(words & text)
            if score or not words:
                scored.append((-score, issue["id"], issue))
        scored.sort(key=lambda s: s[:2])
        return {"issues": [{k: i[k] for k in ("id", "title", "status")} for *_, i in scored]}

    def get_issue(issue_id: int) -> dict:
        """Get one issue by its id, including its body, labels and comments."""
        return _issue(state, issue_id)

    def create_issue(title: str, body: str = "", labels: list[str] | None = None) -> dict:
        """Create a new issue in the project's issue tracker. Returns the new issue's id."""
        new_id = state.data["next_id"]
        state.data["issues"][str(new_id)] = {
            "id": new_id,
            "title": title,
            "body": body,
            "status": "open",
            "labels": list(labels or []),
            "comments": [],
        }
        state.data["next_id"] = new_id + 1
        return {"id": new_id}

    def add_comment(issue_id: int, text: str) -> dict:
        """Add a comment to an existing issue."""
        issue = _issue(state, issue_id)
        issue["comments"].append(text)
        return {"issue_id": issue_id, "comments": len(issue["comments"])}

    for fn in (search_issues, get_issue, create_issue, add_comment):
        server.tool()(_guard(state, fn))
    return server


SAMPLE_DATA: dict[str, Any] = {
    "next_id": 4,
    "issues": {
        "1": {
            "id": 1,
            "title": "Login times out after 30 seconds",
            "body": "Users on slow connections are logged out while signing in.",
            "status": "open",
            "labels": ["bug"],
            "comments": [],
        },
        "2": {
            "id": 2,
            "title": "Add dark mode to settings page",
            "body": "Several users asked for a dark theme.",
            "status": "open",
            "labels": ["feature"],
            "comments": ["Design is ready."],
        },
        "3": {
            "id": 3,
            "title": "Export to CSV drops the last row",
            "body": "The final row of every export is missing.",
            "status": "closed",
            "labels": ["bug"],
            "comments": ["Fixed in 2.0."],
        },
    },
}
