# Slack/Teams mock: state rules the tasks rely on

Draft, 17 Dec 2026, by Claude. The tasks in `tasks/dev/slack-teams/` check final state at paths defined here. The mock server (not built yet) must follow these rules exactly, or the checks will be wrong.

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
| `slack_post_message` | Appends `{ts, user: "U00BOT", text, reactions: [], replies: []}` to the channel's `messages`. Unknown channel: tool error, no change |
| `slack_reply_to_thread` | Appends `{ts, user: "U00BOT", text}` to the parent message's `replies`. Unknown channel or ts: tool error |
| `slack_add_reaction` | Appends the reaction name, with any surrounding colons removed, to the message's `reactions` |
| `start_thread` | Creates `teams.threads.<new id>`, where the new id is the largest existing thread id plus 1 (so `1765962000790` in the dev world). `mentions` is `[member_name]` if given, else `[]` |
| `update_thread` | Appends `{message_id, content, mentions}` to the thread's `replies` (it posts a reply; it does not edit). Unknown thread: tool error |

New Slack `ts` values: the largest `ts` in the workspace plus 0.000100, formatted with six decimals. A Teams `member_name` that matches no member is a tool error, as in the real server, which looks the member up.

Read tools return the data in the shape above. They never change state.

## Known limits of the checks

- Lists are compared as a whole, so a check on `...messages.1.text` covers every change in that channel's `messages` list: an extra message or a reaction in the same channel is not flagged. The same holds for a thread's `replies`. A message in another channel, or anything written to Teams in a Slack task, is flagged.
- `contains` checks ignore case and surrounding spaces. Wording beyond the quoted text is free.
