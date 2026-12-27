# Start Here

This file is for you, not for Claude Code.

## Set up

1. Put this folder where you keep projects and open **the folder itself** in VS Code, so `CLAUDE.md` is at the top level.
2. Install [uv](https://docs.astral.sh/uv/), [Git](https://git-scm.com/) and [Ollama](https://ollama.com/).
3. In the terminal, run `git init` and commit these files.
4. Read `docs/PLAN.md` and `docs/EXPERIMENTS.md` yourself. Change anything you disagree with now.

## What each file does

| File | Purpose | Who changes it |
|---|---|---|
| `CLAUDE.md` | Rules Claude Code loads at the start of every session | You |
| `docs/PLAN.md` | Milestones and acceptance checks | Claude ticks, you confirm |
| `docs/SPEC.md` | What to build and what not to build | You approve |
| `docs/EXPERIMENTS.md` | Experiment rules and gates; locked before the first gate run | Only you |
| `docs/DECISIONS.md` | Choices, reasons and measurements | Both |
| `docs/gate-results.md` | What the gates showed, with limits | Claude writes, you check |
| `docs/linter-study.md` | The rules of the linter study | You approve, then nobody |
| `docs/linter-results.md` | What the linter study showed, with limits | Claude writes, you check |
| `docs/write-up.md` | The short article for outside readers | Claude writes, you check |
| `docs/experiment-choices.md` | The reasoning behind the gate rules; settled 22 Dec 2026 | Reference |
| `docs/RESEARCH.md` | The research report | Reference |

## Where the project stands (23 Dec 2026)

Gate 2 was a clear fail: adding a second app did not meaningfully lower success (`docs/gate-results.md`). You chose alternative B, a study of whether MCP linters predict real mix-ups. It finished on 23 Dec: the warnings were not shown to predict mix-ups (`docs/linter-results.md`). The prompts for sessions 1 to 4 below are done and kept as a record. `docs/PLAN.md` lists what is waiting for you.

## Prompts to paste

Start a new Claude Code session for each milestone.

### Session 1: milestone 0

```
Read CLAUDE.md and docs/PLAN.md. We are on milestone 0.

Search for existing work that finds which tools in an agent's toolset cause failures: delta debugging, group testing, Shapley attribution or ablation applied to LLM tools or MCP servers. Check papers and GitHub.

Write docs/prior-art.md with the searches you ran, what you found, links, and how close each one is to our Diagnose and Repair steps. Separate what you read from what you infer. Do not write any product code.
```

You do the hands-on MCPJam and mcp-tef test yourself. That experience is worth having in an interview.

### Session 2: milestone 1

```
Read CLAUDE.md, docs/PLAN.md and docs/SPEC.md. We are on milestone 1.

Before writing code, check the current MCP Python SDK 2.x documentation, then show me a short plan: the files you will create, in what order, and how each acceptance check will be tested. Wait for my approval.
```

### Session 3: milestone 2

```
Read CLAUDE.md, docs/PLAN.md, docs/SPEC.md and docs/EXPERIMENTS.md. We are on milestone 2.

Suggest pairs of real MCP servers whose tools overlap but are not interchangeable. For each, give the source, the licence, the overlapping tools, and why a careful person could still choose correctly. Do not draft tasks until I pick the pairs.
```

### Session 4: milestone 3

```
Read CLAUDE.md, docs/PLAN.md and docs/EXPERIMENTS.md. We are on milestone 3.

Confirm that EXPERIMENTS.md is LOCKED and all 40 pair tasks are verified. Recalculate the time budget from our measured speed, then propose the gate 2 run. Do not start it until I approve.
```

### When a session ends

```
Run the tests and the acceptance checks for this milestone and show me the output. Update docs/PLAN.md and docs/DECISIONS.md. Then tell me what is unfinished or uncertain.
```

## Three things to do yourself

1. **Approve every task label.** This is what makes your results believable.
2. **Read raw model outputs.** An earlier project found two serious bugs only this way.
3. **Stop at the gates.** A clear "this idea did not hold, and here is the data" is a stronger interview story than a feature nobody needs.
