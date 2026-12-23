# MCP Toolset Workbench

**Do AI assistants pick the wrong tool when you give them too many similar ones? This project measures it.**

![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![Runs locally](https://img.shields.io/badge/runs-locally%2C%20no%20API%20key-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Status](https://img.shields.io/badge/status-research%20in%20progress-orange)

We gave an AI model this request:

> Reply in the **Teams** thread "Office move" saying "Movers arrive at 8 am."

With only the Teams tools available, it looked in Teams. Then we made the Slack tools available too, and asked again:

```text
slack_reply_to_thread(channel_id="CHANNEL_ID", thread_ts="THREAD_TIMESTAMP", text="Movers arrive at 8 am.")
→ channel_not_found
```

It went to **Slack**, with placeholder or invented IDs, even though the request says Teams. It did this in 5 tries out of 5.

Is that a rare slip or a common problem? And could someone have warned us in advance? Those are the two questions here.

[Results](#results-so-far) · [How it works](#how-it-works) · [Try it](#try-it) · [Limits](#what-this-does-not-show) · [Documentation](#documentation)

## The idea in one minute

An AI model can only write text. To *do* something, such as send a message or edit a file, it needs **tools**. The [Model Context Protocol](https://modelcontextprotocol.io) (MCP) is a common standard for plugging tools in, so adding another app to an assistant is easy.

The model chooses a tool by reading its name and description, much as you would read labels in a toolbox. Some labels look alike:

| Tool | What its label says |
|---|---|
| Slack: `slack_reply_to_thread` | Reply to a specific message thread in Slack |
| Teams: `update_thread` | Update an existing thread with new content |

This project puts a model in front of such toolboxes, gives it everyday tasks, and checks in code whether the right thing happened.

## Results so far

### 1. Does adding a second app make the model worse? Hardly, in our test.

| | Tasks completed |
|---|---|
| Only the app it needs | **66.5%** |
| That app plus a similar one | **65.5%** |

The drop is **1.0 point** (95% interval: -4.5 to 6.0), measured over 400 trials with `qwen3:8b`, a small model that runs on a home computer. We had fixed the rule before the run: a drop of 10 points or more would count as a real problem. This is well short of it.

So what about the Slack mix-up above? It is real, but the model fails that task with Teams alone too, because it guesses the thread ID. Counting only completed tasks hides the mix-up. That is why the second study counts wrong tool calls directly.

[Full result and its limits →](docs/gate-results.md)

### 2. Can a warning tool predict the mix-ups? We could not show it.

Programs called **linters** read tool labels and warn that two of them look easy to confuse. We found no published test of whether those warnings come true, so we ran one. We saved the linters' warnings first. Then the model did 690 trials, with confusing tools planted on purpose, and we compared the two.

| | The model mixed them up (9 cases) | It did not (14 cases) |
|---|---|---|
| **mcp-contrast** warned | 1 | 4 |
| **mcp-lint** warned | 0 | 0 |
| Simply counting shared words warned | 3 | 1 |

A useful linter would warn far more often in the first column than in the second. For mcp-contrast, our main test, the difference is **-17 points** (95% interval: -49 to 16). That range includes zero, so the warnings were **not shown** to predict real mix-ups. It is also wide, so this does not prove that linters are useless.

And the Slack and Teams mix-up at the top of this page? Neither linter warned about it.

[Full result and its limits →](docs/linter-results.md) · [Study rules, fixed in advance →](docs/linter-study.md)

## How it works

```mermaid
flowchart LR
    A["Task<br/>'Reply in Teams...'"] --> B["AI model"]
    T["Tool labels<br/>copied from real apps"] --> B
    B -->|"calls a tool"| C["Pretend app<br/>with invented data"]
    C -->|"result"| B
    C --> D{"Is the app's data<br/>now correct?"}
    D -->|yes| E["Success"]
    D -->|no| F["Failure, with the reason"]
```

- **Real labels, pretend apps.** Tool names and descriptions are copied from real MCP servers. The apps behind them are our own copies with invented data, so nothing real is ever touched.
- **Judged by the outcome.** A trial passes only if the app's data ends up right and nothing else has changed. No AI grades another AI.
- **Fair comparisons.** Both sides get the same tasks, repeated several times. Every comparison comes with an uncertainty range.
- **Rules before results.** Pass marks are written down and committed first. Results are reported whichever way they go.

The apps come in pairs that do similar jobs:

| Pair | What they are for |
|---|---|
| Slack and Microsoft Teams | Work chat |
| GitHub and Jira | Tracking bugs and tasks |
| Obsidian and the file system | Notes and files |

## Try it

You need [uv](https://docs.astral.sh/uv/). It installs Python and everything else.

```bash
git clone https://github.com/yin-0128/mcp.git
cd mcp
uv sync
```

**Recompute the first result from our raw data.** No AI model needed. (The `\` line breaks are for macOS, Linux and Git Bash; in PowerShell, put it all on one line.)

```bash
uv run workbench compare \
  --before results/gate2-qwen3-8b-slack-teams-base.jsonl \
  --before results/gate2-qwen3-8b-github-jira-base.jsonl \
  --before results/gate2-qwen3-8b-obsidian-filesystem-base.jsonl \
  --after results/gate2-qwen3-8b-slack-teams-added.jsonl \
  --after results/gate2-qwen3-8b-github-jira-added.jsonl \
  --after results/gate2-qwen3-8b-obsidian-filesystem-added.jsonl
```

<details>
<summary><b>Run your own trials with a local model</b></summary>

<br/>

Install [Ollama](https://ollama.com). We used a graphics card with 8 GB of memory, and a trial took about 12 seconds.

```bash
ollama pull qwen3:8b
uv run workbench run --model qwen3:8b --num-ctx 24576 --temperature 0.7 --seed 1 \
  --condition added --tasks tasks/dev/slack-teams --task teams-reply-01 --run-id my-first-run
uv run workbench summary results/my-first-run.jsonl
```

`--condition base` shows only the app the task needs. `--condition added` shows both.

</details>

<details>
<summary><b>Run the tests</b></summary>

<br/>

```bash
uv run pytest
```

The tests use a fake model, so they need no graphics card or internet connection.

</details>

## What this does not show

- **One small model.** Larger models may behave differently.
- **Two linters, 23 main cases, and confusing tools we wrote ourselves.** Real servers may differ.
- **40 tasks, most of which name the app.** Vaguer requests may cause more mix-ups.
- **Not every task can show a drop.** 17 of the 40 either always fail or need no tool.
- **It is a test bench, not a live guard.** It does not watch or correct an assistant you are using.

## Documentation

| If you want to know... | Read |
|---|---|
| What we found, in full | [Gate results](docs/gate-results.md), [linter results](docs/linter-results.md), [near-duplicate test](docs/near-duplicate-test.md) |
| The rules of the linter study | [Linter study](docs/linter-study.md) |
| The rules every experiment follows | [Experiment protocol](docs/EXPERIMENTS.md) |
| Why things were done this way | [Decision log](docs/DECISIONS.md) |
| What others have already built | [Prior art](docs/prior-art.md) |
| What comes next | [Plan](docs/PLAN.md) |

<details>
<summary><b>Folder guide</b></summary>

<br/>

| Folder | Contents |
|---|---|
| `src/workbench/` | Runs trials, checks outcomes, compares results |
| `src/mock_servers/` | The pretend apps |
| `definitions/` | Tool labels copied from real servers, with their licences |
| `tasks/` | What the model is asked to do, and the correct outcome |
| `faults/` | Confusing tools we plant on purpose |
| `results/` | Every trial, including failures and errors |
| `docs/` | Rules, decisions and findings |

</details>

## About

This is a learning project. The code was written and the tasks were drafted with Claude; the project owner checked and approved every task used in the experiments.

## Licence

The project's own work is under the [MIT License](LICENSE). The tool definitions copied from real servers (in `definitions/`, and repeated in `toolsets/`) are not ours: they keep their original licences, listed in [`definitions/`](definitions/README.md).
