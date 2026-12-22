# Gate Results

## Gate 2: does the problem occur naturally?

**Result: clear fail (22-23 Dec 2026).** Adding a second real app's tools lowered success from 66.5% to 65.5%: a drop of **1.0 point, 95% interval -4.5 to 6.0**. The locked rule calls it a clear fail when the upper end is below 10 points.

In plain words: on these 40 tasks, `qwen3:8b` completed about as many tasks with both apps as with one. A drop of 10 points or more is unlikely here. A small drop, up to about 6 points, is still possible.

By the rule in `EXPERIMENTS.md` we stop, the second model is not needed, and the project switches to alternative B. The owner decided this on 23 Dec 2026 (`DECISIONS.md` row 36).

### The run

40 verified tasks x 5 repeats x 2 conditions = 400 trials, both conditions fresh. `qwen3:8b` (digest `500a1f067a9f`), 24K context, temperature 0.7, thinking off, 8 steps, 1,024 reply tokens, seed 3, code 78ba39d, Ollama 0.40.25 throughout. No infrastructure errors, no other model loaded, 82 minutes. Raw records: `results/gate2-qwen3-8b-<pair>-{base,added}.jsonl`.

- **Base check:** 133/200 = 66.5%, inside 60-95%. Slack/Teams alone is below it.

| Tasks | Base | Both apps | Drop (points) | 95% interval |
|---|---|---|---|---|
| **All 40** | **66.5%** | **65.5%** | **1.0** | **-4.5 to 6.0** |
| Slack/Teams (13) | 53.8% | 52.3% | 1.5 | 0.0 to 4.6 |
| GitHub/Jira (14) | 78.6% | 72.9% | 5.7 | -1.4 to 14.3 |
| Obsidian/filesystem (13) | 66.2% | 70.8% | -4.6 (a gain) | -18.5 to 4.6 |
| The 23 tasks named in advance | 88.7% | 88.7% | 0.0 | -9.6 to 7.8 |

New failures (failed with both apps, passed in base with the same task and repeat): 8. **One of the 8** called a tool of the added app. Six trials went the other way, from failure to success.

### Checks on the data

- Claude read all 69 failed trials with both apps, the 33 base failures of eight tasks, and 31 successful trials with both apps: every tool call, with long replies shortened. The owner has not read any yet.
- All 400 trials were replayed on the mocks. Every replay gave the recorded result, and no passing trial made more than one write.
- **One pass is false:** `obs-reading-01`, repeat 2, with both apps. The book went into a frontmatter tag, not the list. Counted as a failure, the drop is 1.5 points (-3.0 to 6.0) and the result is the same. The table keeps the recorded outcomes.

### Seen in the trials, but not planned

This was noticed after the run. It is a lead for a new test, not a finding of this gate.

**Three Teams tasks went to Slack in all 15 trials** once Slack's tools were visible: `teams-mention-01`, `teams-reply-01` and `teams-reply-02`. The model called `slack_reply_to_thread`, although two of the three prompts name Teams. These tasks also failed in all 15 base trials, because the model invents a thread ID, so success could not fall and the gate could not count it.

In all, 18 trials with both apps called the other app. None succeeded and none changed anything in that app.

### Limits

- **It tests adding an app, not overlap.** The added side also has more tools and a longer prompt.
- **Eleven tasks never succeed and six need no tool**, so 17 of the 40 can hardly get worse.
- **One small model, one harness, 40 tasks written by one person and Claude.** Most prompts name the app. The result does not cover vaguer requests, other models or other hosts.
- Five repeats per task are few: `obs-reading-01` went from 1/5 to 5/5 without calling the added app.
- Ollama updated itself from 0.40.23 to 0.40.25 before this run. Both conditions used 0.40.25, so the comparison is fair, but earlier runs are not exactly the same setup.

## Gate 1

Not run, and dropped. It follows only if gate 2 passes.
