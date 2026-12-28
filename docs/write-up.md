# Do AI assistants mix up similar tools, and can a linter warn you?

*Two small, pre-planned experiments with one local model. December 2026.*

AI assistants act through **tools**: "post a Slack message", "edit a file". The Model Context Protocol (MCP) makes it easy to plug in more of them. The worry is that a longer list, with more tools that look alike, leads the assistant to pick the wrong one.

We tested that worry twice, and both answers were less dramatic than we expected:

1. **Adding a second, similar app barely changed how many tasks were completed:** 66.5% before, 65.5% after.
2. **Warnings from a tool-checking program were not shown to predict real mix-ups.**

The mix-ups themselves are real, though. The first experiment nearly missed the clearest one.

## How we tested

We copied the tool names and descriptions of six real servers, in three pairs: Slack and Teams, GitHub and Jira, Obsidian and the file system. Behind them we put pretend apps with invented data. A model (`qwen3:8b`, small enough for a home computer) got everyday requests, and code checked whether the app's data ended up right. No AI graded another AI.

The pass marks were written down before each experiment.

## Can the test see harm at all?

First we planted a look-alike tool next to the right one in six tasks. Completed tasks fell from 90% to 50%, a drop of 40 points (95% interval: 8 to 73). Every failed trial on that side had called the look-alike.

This only shows that the test can detect a strong effect. Calling a look-alike fails the task by design, and we wrote the look-alikes ourselves.

## Experiment 1: add a real second app

We ran 40 tasks, 5 times each, with only the app they need and again with its partner app added: 400 trials.

| | Tasks completed |
|---|---|
| Only the app it needs | 66.5% |
| Both apps | 65.5% |

The drop is 1.0 point (95% interval: -4.5 to 6.0). Our mark for a real problem was 10 points, so this was a clear "no" for this model and these tasks.

**What the score hid.** Three tasks ask for a reply in a Teams thread. Once Slack was visible, the model called Slack's reply tool in all 15 trials, although two of the three requests name Teams. The score didn't move, because the model also failed those tasks with Teams alone, by inventing a thread ID. A task that always fails cannot get worse.

## Experiment 2: can a linter see it coming?

Some programs, called linters, read tool descriptions and warn that two look easy to confuse. We found no published test of whether those warnings come true.

We saved the warnings of two linters first. Then we ran 690 trials with 25 planted faults, such as look-alike tools and misleading descriptions. This time we counted **wrong tool calls**, not failed tasks. A case counted as a mix-up if the model called the wrong tool in at least 20% of trials.

| Warned by | The model mixed them up (9 cases) | It did not (14 cases) |
|---|---|---|
| mcp-contrast (our main test) | 1 | 4 |
| mcp-lint | 0 | 0 |
| Counting shared words | 3 | 1 |

A useful linter would warn much more often in the first column. For mcp-contrast the difference is -17 points (95% interval: -49 to 16). The range includes zero, so by our rule the result is **"not shown"**. That is not proof that linters are useless: 23 cases is few, and the range is wide.

We also looked at 54 pairs of real tools. Neither linter warned about any of them, including the one pair the model did mix up: the Slack and Teams reply tools.

## What surprised us

- **A steady success rate can hide a steady mistake.** Count wrong tool calls as well as completed tasks.
- **Tools can be mixed up without sharing many words.** A planted Obsidian tool with very similar wording was called in 7 of 30 trials. A planted GitHub tool, `open_issue`, shares few words with the right one, `issue_write`, and was called in 9 of 10.
- **Our own checks were wrong at first.** In the first run, 4 of 127 passes were false: for example, a line had been added to the wrong part of a note. We found this by replaying every pass, then fixed the checks and ran the affected tasks again.

## Limits

- **One small model.** Larger models may behave differently.
- **Our own test program.** It decides what the model sees, so the results do not describe any particular assistant or MCP in general.
- **Tasks and planted faults written by us.** Most requests name the app. Vaguer requests may cause more mix-ups.
- **17 of the 40 tasks can hardly get worse:** 11 always fail and 6 need no tool.
- **Adding an app also makes the tool list longer.** Experiment 1 cannot separate that from similarity.
- **One mix-up in experiment 2 was not caused by its planted fault.** It was the Slack and Teams one, which happens without it. It still counts, because the rules were fixed.
- **Not yet checked by a second person.** One person approved the task answers. An AI assistant asked to label 30 of the 40 tasks agreed on all 30, but that is not a check by a person. One is planned for January 2027.

## Who did what

Claude, an AI model, wrote the code, drafted the tasks and wrote this article. It also read the trials that were checked by hand. The project owner made the decisions and approved every task used in the experiments.

## Check it yourself

All the raw trials are in the repository. With [uv](https://docs.astral.sh/uv/) installed, this recomputes the main numbers above and compares them with the published ones. It needs no AI model:

```bash
git clone https://github.com/yin-0128/mcp.git
cd mcp
uv sync
uv run workbench reproduce
```

More detail: [near-duplicate test](near-duplicate-test.md), [experiment 1](gate-results.md), [experiment 2](linter-results.md) and [its rules](linter-study.md).
