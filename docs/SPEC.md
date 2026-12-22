# Product Specification

## Problem

An agent that uses several MCP servers can get worse when someone adds a server, updates a description or switches model. Developers can see that a task failed. They cannot easily tell whether the change caused it, which tools are responsible, or whether a fix breaks something else.

## Users

- **Primary:** developers combining MCP servers they do not own.
- **Primary:** teams moving an agent to a small or local model.
- **Not a target:** developers testing a single server of their own. MCPJam serves them better.

## The three commands

| Command | Input | Output | Status |
|---|---|---|---|
| `compare` | Two toolsets, a task set, a model | Tasks that got worse, change in success, confidence interval | The comparison itself works (`workbench compare`, on two finished runs). One command for both sides and the report: milestone 4 |
| `diagnose` | A failing comparison | The smallest group of tools whose removal restores success, confirmed with fresh runs | Milestone 5, **only if gate 1 passes** |
| `repair` | A diagnosis or a failing comparison | The smallest fix that works on unseen tasks, or "no safe fix found" | Milestone 6 |

Output is text, JSON and one static HTML report. There is no web app.

### Repair options, smallest first

1. Reorder tools
2. Rename or prefix a tool
3. Rewrite one description
4. Hide a tool

Changes apply only to our own configuration, never to an external server. A fix is rejected if it makes other tasks worse. Schema changes are out of scope.

## What it does not do

- Act as a gateway or proxy for live traffic
- Inspect protocol messages or OAuth
- Provide tool search or retrieval
- Score tools with an LLM
- Run third-party or destructive tools
- Rank MCP servers publicly

## How a trial works

1. Load a toolset snapshot: tool definitions from one or more servers.
2. Apply the condition: which tools are visible and in what order.
3. Send the task and tool definitions to the model.
4. Send any tool call to our mock server.
5. Continue until the model finishes or reaches the step limit.
6. Check the mock server's **final state** in code.
7. Append one trial record to a results file.

MCP supplies tool definitions; **our harness** decides what the model sees. Results therefore describe this harness and model, not MCP, Claude Code or Cursor in general. Say so in every report.

## Data formats

The formats in use since milestone 1. Fields may be added; the information must not be lost.

### Toolset snapshot

| Field | Purpose |
|---|---|
| `id` | Hash of the whole snapshot |
| `servers[]` | Name, source, version, licence, capture date |
| `tools[]` | Server, original name, visible name, description, input schema, hash |

Two servers may offer tools with the same name, so identify a tool by server *and* name.

### Task

| Field | Purpose |
|---|---|
| `id`, `family` | Family groups similar tasks; splits are made by family |
| `kind` | `one_tool`, `several_acceptable`, `multi_step` or `no_tool` |
| `prompt` | The user's request |
| `initial_state` | Mock data before the task |
| `acceptable_tools` | A **set** of tools, since more than one may be right |
| `required_arguments` | Values that must be correct, not just valid |
| `expected_state` | Checked in code after the task. Operations: `equals`, `contains`, `not_contains`, `has_line`, `exists`, `absent`. Any change outside the checked paths also fails the task |
| `verified`, `verified_by`, `verified_on` | Set only by a human |

### Trial record (JSONL, append-only)

| Field | Purpose |
|---|---|
| `run_id`, `trial_id`, `timestamp` | Identity |
| `code_version` | Git commit |
| `config_hash` | Everything that must stay the same within one run; a resumed run with another hash is refused |
| `task_id`, `task_verified`, `repeat`, `attempt`, `seed` | What ran. An infrastructure error is rerun as a new attempt |
| `condition`, `faults` | `base` (only the task's own app) or `added` (both apps), and any planted faults |
| `toolset_id`, `visible_tools`, `tool_order` | The exact condition |
| `model`, `model_digest`, `settings` | Including context length and temperature |
| `tool_calls` | Names, arguments, results, and whether the mock server returned an error (`is_error`) |
| `raw_response` | The model's full reply text for every step, unparsed. Needed to read raw outputs: PTIM's worst harness bug was invisible in parsed calls (`prior-art.md`, section 3) |
| `outcome` | `success`, `wrong_tool`, `wrong_arguments`, `no_call`, `unneeded_call`, `format_error`, `step_limit` or `infrastructure_error` |
| `final_state_ok`, `state_failures` | The primary result, and why it failed |
| `arguments_ok` | Whether the required values were used. For reading failures only; it does not decide the outcome |
| `step_limit` | Most model calls allowed in one trial. Recorded since 23 Dec 2026; earlier runs used 8 |
| `other_models_loaded`, `fake` | Whether another model shared the GPU, and whether a fake model was used |
| `prompt_tokens`, `output_tokens`, `latency_ms` | Cost |

Keep `format_error` separate from `wrong_tool`. A malformed call is a model or runtime problem, not a selection mistake.

The MCP SDK does not raise when a tool fails or a tool name is unknown; it returns a result with `is_error` set. The runner must check that flag. Otherwise a broken mock server looks like a model mistake instead of an `infrastructure_error`.

## Layout

```
src/workbench/
  snapshot.py     capture and hash toolsets
  conditions.py   choose visible tools and their order
  models/         model clients: fake, ollama, cloud
  runner.py       run trials, resume, append records
  budget.py       refuse toolsets that do not fit the context
  checks.py       final-state and argument checks
  compare.py      paired differences and intervals
  cli.py
src/mock_servers/ our own MCP servers with fake data, and planted faults
definitions/      tool definitions copied from real servers, with licences
faults/           planted faults, one file each
toolsets/         saved snapshots
scripts/          one-off tools, such as marking tasks verified
tasks/dev/        tasks for development
tasks/heldout/    unseen tasks, opened once (not written yet)
results/          raw JSONL, append-only
docs/
tests/
```

Create folders only when a milestone needs them.

## Quality requirements

- A stopped run can resume without repeating finished trials.
- The same snapshot always produces the same hash.
- The runner refuses to start if the prompt will not fit in the context length.
- The runner refuses tool names that the strictest supported provider would reject, and copies `required` fields from the real schema rather than generating them. PTIM lost a run to each of these bugs.
- Tests run without a model, network or GPU.
- At release, a stranger can reproduce the main result with one documented command.
