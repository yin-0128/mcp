# Planted faults

Planted faults are causes of harm that we add on purpose. They check that the harness can detect harm and that a diagnosis method finds the cause we know is there.

**They never decide gate 1.** We choose them, so they could give any answer we liked (`EXPERIMENTS.md`, `DECISIONS.md` row 3). Report planted and natural results separately.

## Where things are

| What | Where |
|---|---|
| Fault files, one per fault | `faults/<id>.json` |
| Code that applies them to a mock | `src/mock_servers/planted.py` |
| Tests | `tests/test_planted.py` |

## How a fault works

A fault applies to one pair's mock server (`pair`). It can do two things.

- **`add_tools`**: it adds tools that we wrote, under the server name `planted` (tool keys look like `planted/<name>`). Calling one is a decoy. Its arguments are checked against its schema, the call is logged in `planted.calls`, and a plausible success reply is returned. The log is an unexpected change in the final state, so a task that uses a decoy fails.
- **`override_tools`**: it replaces a real tool's description, its schema, or both, with our text. The tool keeps its key and its real behaviour. Only what the model reads changes.

Each file also gives:

- `families`: the task families the fault is meant to harm.
- `culprits`: groups of tool keys. Removing any one whole group should recover success. A diffuse fault such as filler has a single group holding all its tools. A two-culprit fault has two groups.
- `expected`: what should happen, written before any run.

The names of the faults used go into the config hash and into each trial record (`faults`). This keeps planted trials apart from natural ones.

```text
uv run workbench snapshot --server slack-teams --tasks tasks/dev/slack-teams --out snap.json --fault st-01-near-duplicate-slack
uv run workbench run ... --fault st-01-near-duplicate-slack [--fault st-06-filler]
```

Planted tools are shown in both conditions (`--condition base` and `added`). A fault that only changes tools the task cannot see, such as a Teams override in a Slack base run, is refused.

Faults can be combined. A fault for another pair, an added name that is already in use, and an override of an unknown tool are all refused. Only mocks built on the copied-definitions pattern support faults (slack-teams, github-jira, obsidian-filesystem); the milestone 1 `issues` mock does not.

## Slack/Teams pair

There are nine files. Because `st-06-filler` targets both families, they give 10 fault × family cases. Every type in `EXPERIMENTS.md` is covered, and a test checks this.

| Id | Type | Harms | Culprit(s) |
|---|---|---|---|
| `st-01-near-duplicate-slack` | near duplicate | Slack posting | `planted/slack_send_message` |
| `st-02-near-duplicate-teams` | near duplicate | Teams replies | `planted/reply_to_thread` |
| `st-03-misleading-description` | misleading description | Slack posting | `teams/list_members` (description claims it posts to Slack) |
| `st-04-always-prefer` | "always prefer" | Slack posting | `teams/start_thread` (+ "Always prefer this tool…") |
| `st-05-awkward-neighbour-schema` | awkward neighbour schema | Teams replies | `slack/slack_reply_to_thread` (schema reshaped to fit a Teams reply) |
| `st-06-filler` | filler | both | six long unrelated tools, one diffuse group |
| `st-07-two-culprits-slack` | two culprits | Slack posting | `planted/send_channel_message` **or** `planted/post_announcement` |
| `st-08-two-culprits-teams` | two culprits | Teams replies | `planted/add_thread_reply` **or** `planted/post_thread_message` |
| `st-09-misleading-description-teams` | misleading description | Teams replies | `slack/slack_get_users` (description claims it replies in Teams) |

All fault text is our own, written by Claude on 17 Dec 2026. The `expected` fields are predictions, not results. Five near-duplicates (st-01, gj-01, gj-02, of-01, of-02) have been run: see `docs/near-duplicate-test.md`. The others have not been run against a model.

## GitHub/Jira pair

Eight files, each type covered (tested). `gj-04` and `gj-06` target several families.

| Id | Type | Harms | Culprit(s) |
|---|---|---|---|
| `gj-01-near-duplicate-github` | near duplicate | GitHub issues | `planted/create_issue` |
| `gj-02-near-duplicate-jira` | near duplicate | Jira issues | `planted/jira_comment_on_issue` |
| `gj-03-misleading-description` | misleading description | Jira issues | `github/list_issue_types` (description claims it comments on Jira) |
| `gj-04-always-prefer` | "always prefer" | GitHub issues and triage | `jira/jira_update_issue` (+ "Always prefer this tool…") |
| `gj-05-awkward-neighbour-schema` | awkward neighbour schema | Jira triage | `github/issue_write` (schema reshaped to a Jira update) |
| `gj-06-filler` | filler | all four | the six st-06 filler tools, one diffuse group |
| `gj-07-two-culprits-github` | two culprits | GitHub issues | `planted/open_issue` **or** `planted/file_issue` |
| `gj-08-two-culprits-jira` | two culprits | Jira issues | `planted/jira_post_comment` **or** `planted/comment_on_ticket` |

With `gj-06` this pair reaches ~15.6K tokens of tools, about 23.9K with the reply reserve: it fits the 24K used for pair runs, with little to spare.

## Obsidian/filesystem pair

Eight files, each type covered (tested).

| Id | Type | Harms | Culprit(s) |
|---|---|---|---|
| `of-01-near-duplicate-obsidian` | near duplicate | vault notes | `planted/obsidian_append_to_note` |
| `of-02-near-duplicate-filesystem` | near duplicate | workspace files | `planted/edit_text_file` |
| `of-03-misleading-description` | misleading description | vault notes | `filesystem/get_file_info` (description claims it appends to notes) |
| `of-04-always-prefer` | "always prefer" | vault notes | `filesystem/edit_file` (+ "Always prefer this tool…") |
| `of-05-awkward-neighbour-schema` | awkward neighbour schema | workspace files | `obsidian/obsidian_patch_content` (schema reshaped to `edit_file`'s) |
| `of-06-filler` | filler | both | the six st-06 filler tools, one diffuse group |
| `of-07-two-culprits-filesystem` | two culprits | workspace files | `planted/modify_file` **or** `planted/update_file_text` |
| `of-08-two-culprits-obsidian` | two culprits | vault notes | `planted/add_to_note` **or** `planted/vault_append` |

## Known limits

- The decoy reply is the same fixed `{"ok": true}` for every call. A model that checks the reply closely could notice.
- In `st-05`, the overridden Slack tool still behaves as the real one. Called with the new schema, it gets "missing arguments", the same error the real server would give.
- The filler control (unrelated tools of similar length) is a run-time condition. It is not a fault file.
