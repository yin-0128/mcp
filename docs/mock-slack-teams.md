# Slack/Teams mock: state rules the tasks rely on

17 Dec 2026, by Claude. The tasks in `tasks/dev/slack-teams/` check final state at paths defined here. The mock server, `src/mock_servers/slack_teams.py`, follows these rules; `tests/test_slack_teams_mock.py` checks it.

One mock server, `slack-teams`, serves both tool sets with the copied definitions (`definitions/slack/`, `definitions/teams/`). Tool keys are `slack/<name>` and `teams/<name>`, as in `toolsets/slack-teams.json`. All people and data are invented (company "Northwind", domain `northwind.example`).

## State layout

```
slack.users.<user_id>                      {id, name, real_name, title}
slack.channels.<channel_id>                {id, name, messages: [...]}
slack.channels.<id>.messages[i]            {ts, user, text, reactions: [names], replies: [{ts, user, text}]}
teams.members.<member_id>                  {id, name, email}
teams.threads.<thread_id>                  {thread_id, title, content, mentions: [names], replies: [...]}
teams.threads.<id>.replies[i]              {message_id, content, mentions: [names]}
```

There is no counter in the state: a counter would change on every write and count as an unexpected change.

## Write rules

| Tool | Effect |
|---|---|
| `slack_post_message` | Appends `{ts, user: "U00BOT", text, reactions: [], replies: []}` to the channel's `messages`. Unknown channel: `{"ok": false, "error": "channel_not_found"}`, no change |
| `slack_reply_to_thread` | Appends `{ts, user: "U00BOT", text}` to the parent message's `replies`. Unknown channel or ts: `ok: false`, no change |
| `slack_add_reaction` | Appends the reaction name, with any surrounding colons removed, to the message's `reactions`. The same reaction twice: `already_reacted` |
| `start_thread` | Creates `teams.threads.<new id>`, where the new id is the largest existing thread id plus 1 (so `1765962000790` in the dev world). `mentions` is `[member_name]` if given and found, else `[]` |
| `update_thread` | Appends `{message_id, content, mentions}` to the thread's `replies` (it posts a reply; it does not edit). Unknown thread: Teams error (isError) |

`slack_post_message` and `slack_reply_to_thread` take a channel ID or a channel name (`#random` or `random`), and answer with the ID. Both call Slack's `chat.postMessage`, whose [documentation](https://docs.slack.dev/reference/methods/chat.postMessage/) accepts public channel names. The other Slack tools take IDs only. `arguments_ok` still compares with the ID, so a successful post by name is recorded with `arguments_ok: false`; the outcome does not use it.

New Slack `ts` values: the largest `ts` in the workspace plus 0.000100, formatted with six decimals. A Teams `member_name` that matches no member (exact name) posts without a mention, as the real server does. A mention puts `<at>Name</at> ` before the content, also as the real server does.

## Errors and responses

The mock copies each real server's error style, because the model sees it:

- **Slack** never marks a result as an error. Missing arguments come back as `{"error": "Missing required arguments: ..."}` and Slack API problems as `{"ok": false, "error": "..."}`. Responses follow the Slack Web API shape (`ok`, `messages` newest first, `members` with `profile.title`).
- **Teams** marks errors with isError: invalid arguments (checked against the copied schema: required, type, `minLength`, `minimum`, `maximum`) and unknown threads. `list_threads` shows each thread as `# **Title**` followed by its content, as the real server's messages do; `get_member_by_name` returns `null` when nobody matches.
- A crash inside the mock is recorded as an infrastructure error, not a model failure.

Read tools return the data in the shape above. They never change state.

## Known limits of the checks

- Lists are compared as a whole, so a check on `...messages.1.text` covers every change in that channel's `messages` list: an extra message or a reaction in the same channel is not flagged. The same holds for a thread's `replies`. A message in another channel, or anything written to Teams in a Slack task, is flagged.
- `contains` checks ignore case and surrounding spaces. Wording beyond the quoted text is free.
