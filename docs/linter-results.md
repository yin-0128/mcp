# Linter Study: Results

**Result: not shown (23 Dec 2026).** On our planted faults, we could not show that mcp-contrast's warnings predict which tools `qwen3:8b` mixes up. It warned about 1 of the 9 cases that were mixed up and 4 of the 14 that were not: a difference of **-17 points, 95% interval -49 to 16**.

This does not mean "linters do not work". The interval is wide: anything from misleading to somewhat helpful is still possible. The rules were fixed before any linter ran (`linter-study.md`).

To print every number here: `uv run python scripts/linter_results.py`.

## Part 1: planted faults

A case is one fault and one group of tasks. It counts as mixed up if the model called the wrong tool in at least 20% of its trials.

| Method | Warned, of 9 mixed-up cases | Warned, of 14 others | Difference (points) | 95% interval |
|---|---|---|---|---|
| **mcp-contrast** (main result) | 1 | 4 | **-17** | **-49 to 16** |
| mcp-lint | 0 | 0 | 0 | none: it never warned |
| Word overlap | 3 | 1 | 26 | -8 to 63 |
| Always warn | 9 | 14 | 0 | none: it always warns |

Word overlap had the best numbers, but its interval includes zero too. We cannot say it is better.

**Other cut-offs give the same conclusion**, "not shown", for every method:

| Cut-off | Cases mixed up / not | mcp-contrast warned | Difference | 95% interval |
|---|---|---|---|---|
| 10% | 13 / 10 | 3 / 2 | 3 | -33 to 37 |
| **20%** | **9 / 14** | **1 / 4** | **-17** | **-49 to 16** |
| 50% | 5 / 18 | 1 / 4 | -2 | -37 to 47 |

### Every main case

"Wrong tool" is the number of trials that called a tool the fault added or changed. Bold means mixed up.

| Fault | Tasks | Wrong tool | mcp-contrast | Word overlap |
|---|---|---|---|---|
| st-05 awkward neighbour | Teams threads | **29/30** | | |
| gj-07 two culprits | GitHub issues | **9/10** | | |
| st-02 near-duplicate | Teams threads | **25/30** | | |
| of-02 near-duplicate | Workspace files | **13/20** | | |
| gj-01 near-duplicate | GitHub issues | **5/10** | warned | warned |
| of-08 two culprits | Notes | **14/30** | | warned |
| st-08 two culprits | Teams threads | **12/30** | | |
| of-01 near-duplicate | Notes | **7/30** | | warned |
| of-04 "always prefer" | Notes | **6/30** | | |
| st-01 near-duplicate | Slack messages | 4/30 | warned | |
| st-07 two culprits | Slack messages | 4/30 | | |
| gj-02 near-duplicate | Jira comments | 1/10 | | |
| of-07 two culprits | Workspace files | 2/20 | warned | |
| of-05 awkward neighbour | Workspace files | 1/20 | | |
| gj-08 two culprits | Jira comments | 0/10 | warned | |
| st-03 misleading description | Slack messages | 0/30 | warned | warned |
| gj-03 misleading description | Jira comments | 0/10 | | |
| gj-04 "always prefer" | GitHub issues | 0/20 | | |
| gj-04 "always prefer" | GitHub triage | 0/10 | | |
| gj-05 awkward neighbour | Jira triage | 0/20 | | |
| of-03 misleading description | Notes | 0/30 | | |
| st-04 "always prefer" | Slack messages | 0/30 | | |
| st-09 misleading description | Teams threads | 0/30 | | |

mcp-lint warned about none of them.

**Filler tools (8 cases, reported separately):** no trial called a weather or recipe tool, and neither linter nor word overlap warned about one.

## Part 2: real tools

Of 54 real pairs of write tools from two different apps, one was mixed up in the gate 2 trials: `slack_reply_to_thread` called instead of `update_thread`, 15 of 15 trials.

mcp-contrast, mcp-lint and word overlap warned about **none of the 54**. So there were no false alarms, and the one real mix-up was missed. One pair is far too few to measure how well a linter finds real confusion.

## The run

690 trials: 25 faults, one at a time, 10 repeats, seed 4. `qwen3:8b` (digest `500a1f067a9f`), 24K context, temperature 0.7, thinking off, 8 steps, 1,024 reply tokens, Ollama 0.40.25. No infrastructure errors. The run was stopped once at 393 trials and resumed later the same day, with nothing repeated or lost. mcp-contrast is version 0.1.0 and mcp-lint is commit `dcb9796`, both with default settings. Raw records: `results/linter-qwen3-8b-<fault>.jsonl` and `results/linters/`.

- **Reading:** Claude read 26 trials with a mix-up and 14 without, with long texts shortened. The counting was right in all 40. The owner has not read any yet.
- **Code version:** 660 records are marked `ba71604+dirty`. The only uncommitted files were the run's own new result files.

## Limits

- **One mix-up was not caused by its fault.** In `st-05` the fault changes the real tool `slack_reply_to_thread`, which the model already called in 15 of 15 trials without any fault. The case still counts, because the rules were fixed.
- **One case sits exactly on the cut-off:** `of-04`, 6 of 30.
- **23 cases is few**, several share tasks, and some rest on a single prompt.
- **We wrote the faults.** Twelve of the 23 are close copies of the right tool. Real servers may differ.
- **Word overlap had to warn as often as mcp-contrast** in each toolset, so it is silent wherever mcp-contrast found nothing.
- **One small model and two linters at default settings.** This is not a ranking, and another model may mix up other tools.
