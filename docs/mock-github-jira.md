# GitHub/Jira mock: state rules

17 Dec 2026, by Claude. Server `github-jira`, in `src/mock_servers/github_jira.py`, checked by `tests/test_github_jira_mock.py`. It serves the copied definitions unchanged (`definitions/github/`: the `issues` toolset, 11 tools; `definitions/jira/`: 11 tools), with tool keys `github/<name>` and `jira/<name>`. Its snapshot id equals `toolsets/github-jira.json` (tested). Tasks for this pair are in `tasks/dev/github-jira/` (14, all verified by the owner), checked by `tests/test_github_jira_tasks.py`; they check final state at the paths below. The sample world (`SAMPLE_DATA`) is invented: repository `northwind/web-app`, Jira projects `OPS` and `PAY`.

## State layout

```
github.repos.<owner/name>                   {owner, name, labels: {name: {...}}, issue_types, issue_fields, issues}
github.repos.<r>.issues.<number>            {number, id, title, body, state, state_reason, status, type,
                                             labels, assignees, milestone, parent, fields, reactions, comments}
github.repos.<r>.issues.<n>.comments[i]     {id, user, body, reactions}
jira.users.<account_id>                     {account_id, display_name, email}
jira.projects.<KEY>                         {key, name, issue_types}
jira.priorities, jira.transitions, jira.fields
jira.issues.<KEY-N>                         {key, project, summary, description, issue_type, status, priority,
                                             assignee (account id), labels, components, parent, resolution,
                                             custom, worklogs, comments}
jira.issues.<K>.comments[i]                 {id, author, body}
```

No counters are stored. New values are derived from what exists:

| New thing | Rule |
|---|---|
| GitHub issue number | Largest number in that repository + 1 |
| GitHub issue id | Largest id across all repositories + 1 (ids are not numbers; `sub_issue_write` takes the id) |
| GitHub comment id | Largest comment id + 1; author `mcp-bot` |
| Jira issue key | `<PROJECT>-<largest number in that project + 1>`, status `To Do`, priority `Medium` |
| Jira comment id | Largest comment id + 1, as a string; author `MCP Bot` |

## Write rules

**GitHub**
- `issue_write` `create`: needs `title`. `status` defaults to `Todo` (only open statuses allowed). `type` must be one of the repository's issue types. A label that does not exist yet is created in `labels`, as GitHub does. `parent_issue_number` sets `parent` (same repository only).
- `issue_write` `update`: replaces the fields given. `state: closed` sets `state_reason` (default `completed`; `duplicate` needs `duplicate_of`). It does not change `status`; `status` on update is refused, pointing to `update_issue_status`.
- `update_issue_status`: sets `status`. Done, Not planned and Duplicate close the issue with the matching `state_reason`; other statuses reopen it.
- `add_issue_comment`: appends a comment and/or a reaction (to the issue, or to a comment with `comment_id`).
- `update_issue_comment`: replaces a comment's body. `sub_issue_write`: `add` (refused if the issue already has another parent, unless `replace_parent`) and `remove`; `reprioritize` is not supported.

**Jira**
- `jira_create_issue`: the issue type must exist in the project. `assignee` is matched by account id, email or display name. `additional_fields` (JSON) may set `priority`, `labels`, `parent`/`epicKey`/`epic_link`, `components`, `resolution`, `customfield_*`.
- `jira_update_issue`: the same fields through `fields` and `additional_fields`, plus `components`, `transition`, `comment` and `worklog`.
- Labels in `fields` or `additional_fields` may be a list or comma-separated text; components must be a list. A value of another shape is skipped, as in the real server (`jira/fields.py` at the pinned commit).
- `jira_transition_issue`: by transition id or name (case-insensitive). Every status except the current one is reachable: To Do (11), In Progress (21), In Review (31), Done (41).
- `jira_add_comment`, `jira_edit_comment`: append or replace a comment body.
- `jira_search`: JQL clauses `field = value`, `!=`, `~` (all words present; word endings and common words are ignored), `in (...)`, `not in (...)`, joined by AND, with OR between groups; `ORDER BY` is ignored. Fields: project, key, status, issuetype/type, priority, assignee (name, email, account id or EMPTY), labels, parent, summary, description, text. Values may be in single or double quotes. Parentheses are refused, except after IN or inside quotes.

## Errors

Both real servers report failures with isError, and so does the mock: invalid arguments (checked against the copied schema), unknown repositories, issues, labels, projects, users, types or transitions, malformed JSON arguments, and features this mock does not support (attachments, comment visibility, JSM `public`, `reprioritize`, cross-repository parents, unsupported JQL). A failed call changes nothing: each call works on a copy that is kept only if it succeeds.

GitHub `search_issues` is "semantic" in the real server. The mock ranks by shared words (three letters or more) in title, body and comments, and supports `repo:`, `is:open|closed`, `label:` and `status:` qualifiers. This is simpler than the real ranking; keep task wording close to issue titles.

## Known limits of the checks

Comments are compared one by one, so an extra comment fails the task (since 23 Dec 2026). Lists of plain values, such as labels, are compared as a whole.
