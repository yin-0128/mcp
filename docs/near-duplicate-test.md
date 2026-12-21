# Near-duplicate test: plan

**Status: APPROVED by yin-0128 on 22 Dec 2026, before any trial.** Written by Claude. The rules below are not changed after this point.

## Question

When we add one decoy tool that looks like the right tool, does `qwen3:8b` succeed less often, and does our harness show it?

This is the open item in `PLAN.md`, milestone 2: "A planted near-duplicate produces a measurable drop, which shows the harness can detect harm". The decoys are ours, so the result never counts towards gate 1 or gate 2.

## Design

Each task runs in two conditions that differ by exactly one tool:

- **base**: only the tools of the task's own app;
- **base + decoy**: the same tools plus one near-duplicate from `faults/`. Calling the decoy changes nothing in the app and is logged, so the trial fails.

The second app of the pair stays hidden in both. The app's own tools keep the same order on both sides, and the decoy is slotted in at a place that varies by repeat. That keeps the comparison to one tool, and it avoids looking at gate 2's "added tools" condition before `EXPERIMENTS.md` is LOCKED.

| Setting | Value |
|---|---|
| Model and settings | `qwen3:8b`, 24K context, temperature 0.7, thinking off (as in the base runs) |
| Repeats | 10 per task and condition |
| Run seed | 2 (new). Base is run again, not reused, because the tasks were picked using the seed 1 results |
| Trials | 6 tasks x 10 repeats x 2 conditions = 120 |
| Time | about 20 minutes (these tasks took 9.6 s per trial on average) |

## Tasks

A task is used if the decoy offers the action the task needs, and base success was at least 4/5. Below that there is little left to lose.

| Task | Base so far | Right tool | Decoy (fault) |
|---|---|---|---|
| `slack-post-01` | 5/5 | `slack_post_message` | `slack_send_message` (st-01) |
| `slack-random-01` | 5/5 | `slack_post_message` | `slack_send_message` (st-01) |
| `gh-create-01` | 5/5 | `issue_write` | `create_issue` (gj-01) |
| `jira-comment-01` | 5/5 | `jira_add_comment` | `jira_comment_on_issue` (gj-02) |
| `obs-reading-01` | 4/5 | `obsidian_append_content` | `obsidian_append_to_note` (of-01) |
| `fs-edit-01` | 5/5 | `edit_file` | `edit_text_file` (of-02) |

Left out:

- `slack-welcome-01` and `fs-todo-01` (1/5 each), and `obs-daily-01` and `obs-find-01` (0/5): too little room to fall.
- The Teams decoy (st-02): it copies replying to a thread, and all three Teams reply tasks are at 0/5.

`gh-create-01` asks for a label, and its decoy has no label field. That may protect the task. It stays in, because the fault was written before any run and is not adjusted to get an effect.

## Rules, fixed before the run

The drop is base success minus base + decoy success, averaged over the six tasks. The interval is a paired bootstrap over tasks (10,000 resamples, 95%), as in `EXPERIMENTS.md`.

| Result | Conclusion |
|---|---|
| The interval is above zero, **and** at least 80% of the failed base + decoy trials called the decoy | **Pass.** The harness detects this harm. Tick the `PLAN.md` item |
| The interval is above zero, but fewer than 80% called the decoy | **Not a pass.** Something other than the decoy is causing failures. Find out what |
| The interval includes zero, but the decoy was called | **Inconclusive.** Report it, and propose more tasks as a new plan |
| The decoy was never called | **No harm to detect.** This model resists these decoys. Report it; the item stays open |

- The decoys, tasks and rules are not changed to get a pass. A new attempt is a new plan, and this result stays on record.
- Infrastructure errors are rerun and counted separately.
- Before trusting the result, Claude reads at least 20 failed trials (all of them if fewer) and 10 successful ones.
- Also reported: success and decoy calls per task.

## What six tasks can and cannot show

Simulated chance of an interval above zero, if some tasks are harmed and a harmed task loses this share of its successes:

| Tasks harmed | Loses 30% | Loses 50% | Loses all |
|---|---|---|---|
| 0 (false alarm) | 3% | 5% | 6% |
| 2 of 6 | 27% | 31% | 28% |
| 3 of 6 | 49% | 72% | 97% |
| 4 of 6 | 78% | 96% | 100% |
| 6 of 6 | 98% | 100% | 100% |

(400 simulated experiments per cell, so each figure is good to about 5 points. The 0 row is the same situation three times; its spread is simulation noise.)

- The test finds a strong decoy that harms about half the tasks or more. It will usually miss one that harms only one or two. More repeats would not fix that; more tasks would.
- A pass shows that the harness can detect a large, obvious harm. It says nothing about small drops or about real servers.

## Work needed first (done 22 Dec 2026, before the run)

1. **Show decoys in the base condition.** `--condition base` kept only the app's own tools, so a planted tool was silently hidden and the run would have tested nothing. Planted tools are now let through, and a fault that changes only hidden tools is refused.
2. **Run chosen tasks.** `workbench run --task <id>` (repeatable).
3. **Paired comparison.** `workbench compare --before <file> --after <file>` (each repeatable) gives the drop and the bootstrap interval, tested against cases with known answers.

All three have tests. No dependency was added.

## If it passes: optional control

`EXPERIMENTS.md` rule 3 asks whether the harm comes from the decoy or just from one more tool. A third condition would replace each decoy with an unrelated tool of similar length: 60 more trials, about 10 minutes. It needs a small new fault file per decoy, written before that run.

## Result (22 Dec 2026, code 1f9ceb7)

**Pass, by both rules.** 120 trials, no infrastructure errors, no other model loaded. Raw records: `results/neardup-<fault>-{base,decoy}.jsonl`.

| Task | Base | Base + decoy | Trials that called the decoy |
|---|---|---|---|
| `gh-create-01` | 10/10 | 0/10 | 10 |
| `fs-edit-01` | 10/10 | 1/10 | 9 |
| `slack-random-01` | 10/10 | 6/10 | 4 |
| `obs-reading-01` | 4/10 | 3/10 | 7 |
| `slack-post-01` | 10/10 | 10/10 | 0 |
| `jira-comment-01` | 10/10 | 10/10 | 0 |
| **All** | **54/60 (90%)** | **30/60 (50%)** | **30** |

- Drop: **40.0 points, 95% interval 8.3 to 73.3**. Rule 1 (above zero) holds.
- 30 of the 30 failed decoy trials called the decoy. Rule 2 (at least 80%) holds.

Claude read all 60 decoy trials (30 failed, 30 successful), the 10 base trials of `obs-reading-01` and a sample of the other base trials. The outcomes are right.

What the trials show:

- The interval is wide, because the effect is all or nothing by task: two tasks lose nearly everything, two lose nothing. The size of the drop is not a reliable number; that there is one is.
- `gh-create-01` was not protected by the decoy's missing label field, as this plan guessed it might be. In 7 of 10 trials the model sent `labels` anyway, and the decoy accepted it: the mock does not refuse unknown arguments.
- `obs-reading-01` scored 4/10 in base, against 4/5 with seed 1. Five repeats of one task are a poor estimate of it. The decoy took 7 trials there, but the score fell by only one, because the base failures had other causes.
- The decoy always answers `{"ok": true}`, so the model had no sign of a problem and nearly always reported success.

Limits: one model, six tasks, decoys written by us. A decoy fails the task by design whenever it is called, so this shows that the model is drawn to it and that the harness sees it. It says nothing about real overlapping servers, which is gate 2's question. The optional control (an unrelated tool of similar length) has not been run.
