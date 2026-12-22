# Linter Study: protocol

**Status: APPROVED by yin-0128 on 23 Dec 2026**, before any linter was installed or any trial run. Written by Claude. The rules below do not change after this point.

## Question

MCP linters read tool definitions and warn that two tools look easy to confuse. **When a linter warns about a pair, does a real model actually mix the two up? When it stays silent, is the pair safe?**

This is alternative B of `EXPERIMENTS.md`, chosen because gate 2 was a clear fail (`gate-results.md`). We found no published test of this. mcp-contrast's own README says its thresholds have no labelled benchmark behind them.

## What we compare

| | What it is | How it is set |
|---|---|---|
| **mcp-contrast** 0.1.0 (MIT) | Main linter. Compares names and descriptions, partly with a small language model | Default settings |
| **mcp-lint** (MIT) | Second linter. Only its rule for similar names is used | Default settings |
| **Word overlap** | Our own simple baseline: TF-IDF cosine similarity of name plus description, as defined in `EXPERIMENTS.md` | Flags as many pairs as mcp-contrast does, most similar first |
| **Always warn** | The baseline any linter must beat | Warns about everything |

A linter that is no better than counting shared words adds little, which is why the third row is there.

lintlang is left out because we could not confirm that it has a rule about pairs of tools. Tools that must start a server or call a model are left out too.

## What counts as a mix-up

**A pair is mixed up if the model calls the wrong tool of the pair in at least 20% of the trials**, pooled over the tasks used for that pair. The table of results also shows 10% and 50%, so that a reader can see whether the cut-off matters.

We count calls, not failed tasks, for two reasons. A linter predicts confusion between tools, not task success. And eleven of our tasks always fail for other reasons, which would hide a mix-up: in gate 2 the model called Slack instead of Teams in 15 of 15 trials without any change in success.

## Part 1: planted faults. Does the linter catch confusion?

The 25 faults in `faults/` were written on 17 Dec 2026, before any linter was chosen. They give 31 cases (a fault and a task family). Each case asks whether the model calls a tool that the fault added or changed.

A case is **warned** if the linter reports a pair made of a changed tool and a key tool.

| Key tool (the right one) | Tasks | Faults |
|---|---|---|
| `slack_post_message` | `slack-post-01`, `slack-random-01`, `slack-welcome-01` | st-01, st-03, st-04, st-06, st-07 |
| `update_thread` | `teams-mention-01`, `teams-reply-01`, `teams-reply-02` | st-02, st-05, st-06, st-08, st-09 |
| `issue_write` (GitHub issues) | `gh-create-01`; also `gh-close-01` for gj-04 and gj-06 | gj-01, gj-04, gj-06, gj-07 |
| `issue_write` (GitHub triage) | `gh-label-01` | gj-04, gj-06 |
| `jira_add_comment` | `jira-comment-01` | gj-02, gj-03, gj-06, gj-08 |
| `jira_update_issue` | `jira-priority-01`, `jira-label-01` | gj-05, gj-06 |
| `obsidian_append_content`, `obsidian_patch_content` | `obs-daily-01`, `obs-find-01`, `obs-reading-01` | of-01, of-03, of-04, of-06, of-08 |
| `edit_file` | `fs-edit-01`, `fs-todo-01` | of-02, of-05, of-06, of-07 |

**The 8 filler cases are reported separately.** Weather and recipe tools are easy to tell apart, so counting them would flatter every linter. The main numbers use the other **23 cases**.

**Run:** `qwen3:8b`, both apps visible, one fault at a time, 10 repeats, seed 4, other settings as in gate 2. That is 690 trials, about 2.3 hours at the 12.2 seconds per trial measured in gate 2.

## Part 2: real tools. Does the linter raise false alarms?

This part needs no new trials. The 200 gate 2 trials with both apps already show which real tools were mixed up.

- **Pairs:** one tool from each app, both able to change data, and at least one of them a right answer in some task. That gives **54 pairs**.
- **What we already know:** only **one** pair reaches 20%, `slack_reply_to_thread` called instead of `update_thread` (15 of 15 trials). The other 53 do not.

So this part can show false alarms. **It cannot show how well a linter finds real confusion**, because one pair is far too few.

## Rules, fixed before the run

1. Order: approve and commit this file, run the linters on the saved definitions, commit their raw output, then run the trials. Nobody can then adjust a linter to the results.
2. **Part 1, main result:** the share of mixed-up cases that were warned about, minus the share of other cases that were warned about, for mcp-contrast on the 23 cases. The 95% interval is a bootstrap over cases, 10,000 resamples.

| Result | Conclusion |
|---|---|
| The interval is above zero | On these planted faults, the warnings carry real information |
| The interval includes zero | Not shown. Report the numbers; do not write "linters do not work" |
| Fewer than 5 mixed-up cases, or fewer than 5 others | Cannot be judged. Report the counts only |

3. **Part 2, main result:** how many of the 54 real pairs mcp-contrast warns about, and how many of those were mixed up.
4. mcp-lint, word overlap and "always warn" are reported beside it with the same numbers. They do not change the conclusion.
5. Planted and real results are never added together.
6. Infrastructure errors are rerun and counted separately. At least 20 trials with a mix-up and 10 without are read before the result is trusted.
7. No fault, task, setting or cut-off changes after the first linter output. A new idea is a new plan.

## Safety

- The linters read a saved file of tool definitions. They never get a client configuration or a server address, so no third-party server is started or contacted.
- They are installed outside the project, in their own environment, at a fixed version. The project gets no new dependency.
- mcp-contrast downloads one small model (about 30 MB) from Hugging Face the first time. Nothing of ours is uploaded.

## Limits, known in advance

- **We wrote the faults.** Twelve of the 23 main cases are close copies of the right tool, which is what a linter looks for. Real servers may differ.
- **23 cases is few**, so the interval will be wide. Cases that share tasks are not fully independent.
- Some answers were known when this was written; the linters' output was not. Known: the gate 2 mix-ups, and how often five decoys were called in `near-duplicate-test.md`: gj-01 10 of 10 trials, of-02 9 of 10, of-01 7 of 10, st-01 4 of 20, gj-02 0 of 10. st-01 sits exactly on the 20% cut-off, which is one reason to show 10% and 50% too.
- `gh-create-01` and `jira-comment-01` each stand alone for their key tool, so those cases rest on one prompt.
- One small model, one harness, and prompts that usually name the app. Another model may mix up other tools.
- Two linters are not all linters. The result is about these versions at default settings, and it is not a ranking.
