# Decisions

Newest at the bottom. Do not rewrite old entries; add a new one that replaces them.

Entries 1–10 are starting proposals from the research phase. Change any you disagree with before milestone 1.

| # | Date | Decision | Reason |
|---|---|---|---|
| 1 | 2026-12-16 | Narrow the project to Compare, Diagnose and Repair | Every block of the original platform already exists in open source. See `RESEARCH.md`, sections 4 and 6 |
| 2 | 2026-12-16 | Run two gates before building Diagnose | The obvious suspect may nearly always be right |
| 3 | 2026-12-16 | Decide gate 1 on natural cases only | We choose the planted faults, so they could produce any answer. This tightens the version in `RESEARCH.md` |
| 4 | 2026-12-16 | Build our own small harness | We need exact control of visible tools, order and prompt length. Revisit if milestone 0 shows mcp-tef or MCPJam can do this |
| 5 | 2026-12-16 | Python with the official `mcp` 2.x SDK | Matches my experience, and the SDK supports the current and earlier protocol versions |
| 6 | 2026-12-16 | Mock servers only during experiments | Safe, repeatable, and lets code check the final state |
| 7 | 2026-12-16 | Ollama first for local models | Simple to set up. Switch to llama.cpp if tool-call parsing or context control causes problems |
| 8 | 2026-12-16 | JSONL for results, no database | Append-only, readable, easy to publish |
| 9 | 2026-12-16 | No LLM judge in the primary result | Adds bias and noise where code can check the answer |
| 10 | 2026-12-16 | Plan for about 25 full tool definitions locally | 32K context on an 8 GB card. See `RESEARCH.md`, section 14 |
| 11 | 2026-12-17 | Ollama client uses the standard library (`urllib`), not a new HTTP dependency | `mcp` 2.3.0 brings `httpx2`, not `httpx`. Relying on another package's dependency breaks when it changes; `urllib` is enough for four endpoints |
| 12 | 2026-12-17 | Final state passes only if every check holds **and** nothing outside the checked paths changed | Positive checks alone miss side effects, such as a comment on the wrong issue or an extra issue |
| 13 | 2026-12-17 | Toolset fit is estimated at 3 characters per token plus 300 tokens of template, with room for a reply at every step; the real count is rechecked on every reply and the run stops if it is near the limit | Ollama has no tokenizer endpoint. Overestimating refuses a borderline toolset instead of truncating it silently |
| 14 | 2026-12-17 | `num_ctx`, temperature and seed have no defaults on the command line | They are experiment choices and must be recorded on purpose. Temperature is yours to set: at 0, repeats differ only by tool order |
| 15 | 2026-12-17 | Mock servers record their own crashes, which become `infrastructure_error`, separate from tool errors meant for the model | The SDK returns both as `is_error=True`, so the result alone cannot tell a harness bug from a model mistake |
| 16 | 2026-12-17 | A resumed run must use the same configuration (model digest, settings, toolset, tasks, seed, prompt); otherwise it is refused | Mixing configurations in one results file would silently corrupt a comparison |
| 17 | 2026-12-17 | Thinking is off by default (`--think` to turn on), and is recorded | Thinking multiplies time per trial. Whether to use it is open; decide before the gate runs |
| 18 | 2026-12-17 | Milestone 2 uses three server pairs: GitHub issues vs Jira, Slack vs Teams, Obsidian vs filesystem | Chosen by you from `server-pairs.md`. All are MIT or Apache-2.0, and each has overlap a careful person can still resolve |
| 19 | 2026-12-17 | Definitions are copied where the source stores them as data (GitHub snapshots, Slack and Obsidian literals) and rebuilt from source where the server generates them at run time (Jira, Teams, filesystem); each `source.json` says which | Running third-party servers to list their tools is forbidden. Rebuilt definitions were checked against the projects' own docs or tests |
| 20 | 2026-12-17 | Jira uses 11 of its ~60 tools, matching the jobs in GitHub's `issues` toolset; the other servers use their whole toolset or (GitHub) the `issues` toolset | Keeps the pair comparable and within the context limit. Claude's choice; change it if you prefer another subset |
| 21 | 2026-12-17 | Only `name`, `description` and `inputSchema` are kept; `annotations`, `_meta`, `title` and `outputSchema` are dropped | The runner shows the model only these three (as Ollama `tools`) |
| 22 | 2026-12-17 | Slack/Teams tasks share one invented world and one mock server, `slack-teams`, whose write rules are fixed in `docs/mock-slack-teams.md` before the mock is built; the tasks live in `tasks/dev/slack-teams/` | The runner takes one mock server per run, and a wrong-system write must show up as an unexpected change. Fixing the rules first lets the checks be tested now |
| 23 | 2026-12-17 | The Slack/Teams mock uses the SDK's low-level `Server` and serves the copied definitions as they are; each tool is mapped to its real server (`slack`, `teams`) for tool keys and snapshots; Slack and Teams keep their own error styles | `MCPServer` rebuilds schemas from Python signatures, so the model would see different text. With the mapping, the mock's snapshot id equals `toolsets/slack-teams.json` (tested). Error style is part of what the model sees |
| 24 | 2026-12-17 | The GitHub/Jira mock follows the same pattern (low-level `Server`, copied definitions, tools mapped to `github` and `jira`). Arguments are checked against the copied schemas; each call works on a copy kept only on success; unsupported features answer with isError instead of being faked | Both real servers report errors with isError. A half-applied failed call would leave state no real server leaves. Refusing unsupported features is honest and visible in the raw outputs |
| 25 | 2026-12-17 | State paths may contain dots in dict keys (file names): `get_path` takes the longest matching key. A mock may name bookkeeping paths (`volatile`, here modification times) that the unexpected-change rule ignores | Files are keyed by path, as the real stores are. Modification times change on every write; counting them would fail every correct write, while the write itself is still checked through the file content |
| 26 | 2026-12-17 | Planted faults are JSON files in `faults/` applied to a pair's mock at run time: added tools are served as server `planted` and act as decoys that log their calls (an unexpected change, so the task fails); overrides change only a real tool's description or schema, not its behaviour. Fault ids go into the config hash and every trial record. First set: 9 faults on Slack/Teams, every `EXPERIMENTS.md` type | The base toolsets and their ids stay untouched, so natural and planted runs cannot be mixed up. Logging decoy calls makes harm visible through the same state checks as real tools. Behaviour-preserving overrides isolate the effect of the text the model reads |
| 27 | 2026-12-17 | Pair runs use a 32K context (`--num-ctx 32768`), your choice. GitHub/Jira and Obsidian/filesystem need it; Slack/Teams fits 16K but can use the same 32K so pairs are run alike. First 10 GitHub/Jira draft tasks written (5 GitHub, 5 Jira; all four kinds) | Keeps every tool's full definition, the default 8 steps and 1,024 reply tokens. Not yet measured: whether the chosen model at 32K fits in the 8 GB of VRAM (DECISIONS, facts observed); if it spills to CPU, record the speed and reconsider |
| 28 | 2026-12-17 | Keep three prompts that do not name the app (`slack-thread-01`, `slack-react-01`: `#channel`; `teams-reply-02`: a thread title), your decision. Lookup tools a model would naturally call first are listed as acceptable in 10 tasks | The implicit cues are still enough for a careful person and are closer to real requests. Success is judged on state; listing lookups only keeps a failed trial from being classed `wrong_tool` because of a harmless read |
| 29 | 2026-12-21 | Pair runs use a 24K context (`--num-ctx 24576`), your choice. Replaces the 32K in row 27 | About 19% faster in the timing check, and less of the model runs on the CPU (15% against 22%). Every pair fits, with each planted fault on its own; the tightest is `gj-06-filler`, ~23.9K of 24.6K by the runner's high estimate |
| 30 | 2026-12-22 | The 60-95% base success check applies to the total over all pairs, not to each pair, your decision | 13-14 tasks per pair leave each pair's rate very uncertain. Decided after the results were known: the total passes (66.5%), Slack/Teams alone does not (55.4%), so report the per-pair rates next to the total. `EXPERIMENTS.md` does not say which is meant; that wording is yours to add |
| 31 | 2026-12-22 | `obs-reading-01` keeps its check, your decision: a pass may include a web link nobody asked for | The book is added to the right note, which is what the task asks |
| 32 | 2026-12-22 | `PLAN.md` rewritten by Claude at your request: levels of success, main risks, a list of what waits for you, and what "done" means for later milestones. The gates and the STOP step are unchanged. Two milestone 2 items were reworded to match row 18 (three pairs, not 4-5 servers) | The first plan was written before anything was measured. The main finding of the review: gate 1 needs 15 natural failing cases, and the present tasks can give at most 8 per model (`experiment-choices.md`, choice 7) |
| 33 | 2026-12-22 | All eight open points of `EXPERIMENTS.md` settled as suggested in `experiment-choices.md` (1A to 8A), your decision; the text was pasted in by Claude at your request. Includes: `qwen3:8b` with thinking off for gate 2 (closes row 17), and gate 1's 15-case rule kept, so Diagnose will probably not be built | Fixed before any gate trial. The file stays DRAFT until you lock it |
| 34 | 2026-12-22 | When the second app is added, the base tools keep their order and the added tools are slotted in at seeded places. Base runs give the same order as before (tested against a recorded run) | With one shuffle over all tools, the two sides of a pair would differ in order as well as in toolset |
| 35 | 2026-12-23 | Whole-project review, your approval of the plan. Done now, because it cannot change an outcome: `compare` counts calls to tools shown only on the second side (decoys or the added app) and refuses swapped sides; `summary` warns about trials with only infrastructure errors; records store `step_limit`; documents corrected. **Held back until gate 2 is decided:** (1) a check on one list item covers the whole list, so posting twice can pass; (2) badly shaped nested arguments crash a mock and count as infrastructure errors; (3) a `null` in a label list crashes the final check; (4) `obs-find-01`, `fs-edit-01`, `fs-copy-01`, `fs-todo-01` and `obs-frontmatter-01` accept some wrong results | A second model would have had to face the same tasks and checks. None of the four changed a gate 2 result: every trial was replayed and every pass checked. The one false pass (`obs-reading-01`) comes from the loose check kept in row 31 |
| 36 | 2026-12-23 | **Gate 2 decided: switch to alternative B**, your decision. New question: do MCP linters predict which tools a model really mixes up? Diagnose, Repair and gate 1 are dropped; `PLAN.md` has new milestones 4 to 6 | The locked rule for a clear fail (1.0 point, 95% interval -4.5 to 6.0) |
| 37 | 2026-12-23 | The fixes held back in row 35 are made. Records in a list are compared one by one, so posting twice fails. Badly shaped arguments get a normal tool error, tested with 250 odd argument sets for every tool. Odd values fail a check instead of crashing it. New check `line_under`. Five tasks check whole texts or sections. `slack-random-01` is now `one_tool` and `obs-reading-01` `several_acceptable`. You approved these seven tasks again the same day. `obs-reading-01` keeps its check (row 31) | Replaying the recorded trials with the new code changes no outcome in gate 2, the reruns or the near-duplicate test. Only the replaced first base runs differ, for the mistakes already corrected on 22 Dec |
| 38 | 2026-12-23 | Linter study protocol approved by you (`linter-study.md`), before any linter was installed. It counts calls to the wrong tool, not failed tasks | A linter predicts confusion, not success. Eleven tasks always fail for other reasons and would hide a mix-up |
| 39 | 2026-12-23 | Our own work is published under the MIT License, your decision. Copied tool definitions keep their own licences | The repository is public, and without a licence others had no clear permission to reuse the code |
| 40 | 2026-12-23 | **Linter study finished: not shown.** mcp-contrast warned about 1 of 9 mixed-up cases and 4 of 14 others, -17 points, 95% interval -49 to 16. Neither linter, nor word overlap, warned about any of the 54 real pairs, one of which was mixed up. Written up in `linter-results.md`, publication approved by you | The rule fixed in `linter-study.md`: the interval includes zero. 690 trials, no infrastructure errors |
| 41 | 2026-12-28 | Milestone 5 (compare for others) is skipped and milestone 6 (publish) started, your decision. New command `workbench reproduce` | Both questions are answered, and `PLAN.md` says to cut milestone 5 first. The command checks the published numbers against the raw trials, so a mistake in either shows up |
| 42 | 2026-12-28 | AI cross-check of the task labels: you had an AI fill in a sheet for 30 randomly chosen tasks (10 per pair). All 30 match the approved labels: every tool listed is an accepted one, and no required tool is missing. **It does not replace the check by a person**, which stays open | `PLAN.md` asks for a second person, or you after two weeks. An AI may share the blind spots of the AI that drafted the tasks. Which AI it was, and whether it could see the approved labels, was not recorded |

## Facts observed on this machine (17 Dec 2026, by Claude, read-only)

Not decisions; they bear on entries 7 and 10 and the model question.

- GPU: RTX 4060, 8188 MiB, driver 617.42. Python 3.12.10 and Git 2.53 are installed. `uv` 0.13.16 was installed on 17 Dec 2026 (winget).
- Ollama 0.40.22 is installed and is also used by other work on this machine. Installed: `qwen3.5:9b` (ID `56671c2ab938`, 6.6 GB), `qwen3:8b` (ID `500a1f067a9f`, 5.2 GB), `qwen3-embedding:0.6b`. The ID shown by `ollama list` is a short digest; record the full one from `ollama show` when choosing.
- Seen in `ollama ps` while another workload had it loaded (not our own measurement): `qwen3.5:9b` at a 16K context ran 12% on CPU, 88% on GPU, with 7.2 GB of VRAM in use. So the 32K-on-8-GB assumption behind entry 10 likely **does not hold for this tag**. It is larger than the 5.3 GB Q4 figure in `RESEARCH.md`. Measure before choosing; a smaller quantisation or `qwen3:8b` may be needed.
- **The GPU is shared with other work on this machine.** A run while another model is loaded would be slower and distort the seconds-per-trial measurement. Check `ollama ps` before a run; each record lists any other loaded model in `other_models_loaded`.

## Seconds per trial (measured 21 Dec 2026, by Claude)

A timing check, not an experiment result: the tasks were unverified (`--allow-unverified`). `qwen3:8b` (digest `500a1f067a9f`), Ollama 0.40.23, temperature 0.7, seed 1, thinking off, no other model loaded. The first trial of each run is left out of the averages (it can include model loading). Raw records: `results/timing-*.jsonl`.

| Run | Trials | Median | Mean | Range | First trial | Placement |
|---|---|---|---|---|---|---|
| Practice issues mock, 16K | 15 | 5.8 s | 5.6 s | 2.8-9.0 s | 58.6 s | 100% GPU |
| GitHub/Jira, 22 tools, 32K | 28 | 19.7 s | 20.9 s | 14.4-31.8 s | 25.3 s | **22% CPU, 78% GPU** |
| GitHub/Jira, 22 tools, 24K, after the search fix | 28 | 16.6 s | 17.0 s | 12.1-21.3 s | 19.5 s | 15% CPU, 85% GPU |

- **32K does not fit in the 8 GB of VRAM** with this model (8.1 GB needed), which answers the open point in row 27. The slower pair runs come from both the CPU share and the much longer prompt; this check cannot separate the two.
- **The runner's token estimate is high.** GitHub/Jira prompts were 9.1K-9.6K tokens as counted by Ollama, against an estimate of ~13.6K. The estimate plus the reply reserve is ~21.8K, so 24K (`--num-ctx 24576`) passes the size check; the longest prompt was 9,638 tokens at both sizes.
- **24K is about 19% faster than 32K** (mean 17.0 s against 20.9 s), but still not fully on the GPU (7.4 GB). The mocks' search fix came between the two runs, so a small part of the difference may come from different tool replies; the number of model calls was close (56 against 54). Pair runs now use 24K (row 29).
- **Time budget at the GitHub/Jira speed** (the largest pair, so probably the slowest): gate 2, 400 trials, ~2.3 h per model; gate 1, 15,000-20,000 trials, ~87-116 h. At 24K: ~1.9 h and ~71-94 h. `EXPERIMENTS.md` assumed 3-6 s and 13-33 h.

Mock problems seen in the raw outputs, **fixed 21 Dec 2026** (with tests; tool definitions and snapshot ids unchanged):

- Jira mock: JQL with single-quoted text was refused, and `~` needed exact word parts, so "failing" did not find "Refunds fail". Atlassian documents both quote styles and word stemming. Both `jira-assign-01` failures began with this; at 24K both searches found PAY-3 (one trial then succeeded, one called the wrong tool).
- Practice mock: a search needed every word and returned blank text when nothing matched. It now ranks by matching words and returns an explicit empty list. All four `issues-comment-01` failures began with this; not rerun on the model yet.
- Jira mock: `labels` given as plain text was split into single letters. An earlier note here said real Jira would refuse such text; that was wrong. The pinned server source reads it as a comma-separated list, and the mock now does the same. Seen once (`jira-label-01`); that trial fails either way, because it dropped the existing label.

## Base success (measured 22 Dec 2026, by Claude)

40 verified tasks x 5 repeats, each task seeing only its own app's tools (`--condition base`). `qwen3:8b`, 24K context, temperature 0.7, seed 1, thinking off, code `f72a38c`, no other model loaded, no infrastructure errors. Raw records: `results/base-qwen3-8b-24k-*.jsonl`. Intervals: 95%, bootstrap over tasks, 10,000 resamples (one-off script, not yet tested code in the workbench).

| Tasks | Success | Rate | 95% interval |
|---|---|---|---|
| Slack/Teams | 30/65 | 46.2% | 23-69% |
| GitHub/Jira | 52/70 | 74.3% | 51-93% |
| Obsidian/filesystem | 45/65 | 69.2% | 46-91% |
| **All** | **127/200** | **63.5%** | **49-78%** |

By kind: no tool 30/30, one tool 61/75, several acceptable 27/40, multi-step 9/55. Mean 10.0 s per trial.

- The overall rate is inside the 60-95% base check, near its lower edge; the interval reaches below it.
- 23 tasks passed 5 of 5 and 12 passed 0 of 5. A task at 0 of 5 cannot show harm from added tools.
- Most failures come from guessing an ID, channel, path or heading instead of looking it up.

**Four of the 127 passes are false.** Every passing trial that called a tool was replayed on the mock and its real change read:

- `obs-daily-01` (3 passes): the line went into the note's frontmatter, not its body.
- `obs-task-01` (1 pass): a ticked copy was added above the original, which stayed unticked.

Both checks only ask whether the note contains some text. Counted as failures: 123/200 (61.5%) overall, 41/65 (63.1%) for Obsidian/filesystem. The table keeps the recorded outcomes. Fixed on 22 Dec 2026 after the run: `obs-daily-01` now needs both items as whole lines in the note's body (`has_line`), and `obs-task-01` also needs the unticked line to be gone (`not_contains`). Both tasks are `verified: false` until the owner approves them again.

Mock behaviour changed on 22 Dec 2026, after the run (the results above are as measured, with the old behaviour):

- Slack: posting to a channel by name (`#random`) was refused and is now accepted. Slack's `chat.postMessage` documentation accepts public channel names. All 5 `slack-random-01` failures are this. All 5 `slack-welcome-01` trials also used the name; four wrote a placeholder instead of the person's name, and one was correct apart from this.
- Obsidian: letter case in paths is now ignored. Before, `Reading List.md` created a second note next to `Reading list.md` in `obs-reading-01`. A vault on Windows or macOS would normally open the existing note; on Linux it would not.

Replaying the recorded tool calls of all 200 trials through the changed mocks and checks (no model involved) gives Slack/Teams 36/65, GitHub/Jira 52/70 and Obsidian/filesystem 45/65. Ten failures become passes (`slack-random-01` 5, `slack-welcome-01` 1, `obs-reading-01` 4) and the four false passes become failures. This is not a new measurement: the model never saw the changed replies. A rerun of the two affected pairs replaces it.

**Slack/Teams rerun (22 Dec 2026, code 8e211ab, `results/base2-qwen3-8b-24k-slack-teams.jsonl`):** 36/65 = 55.4% (95% interval 31-78%, tasks resampled), against 30/65 = 46.2% (23-69%) before. Change: +9.2 points (0 to 26). Only `slack-random-01` (0/5 to 5/5) and `slack-welcome-01` (0/5 to 1/5) changed. Same settings and same seeds as the first run, so this confirms the effect of the fix but is not an independent second estimate. No infrastructure errors, no other model loaded. The rate is below the 60-95% target, and the interval includes 60%. The five tasks at 0/5 fail mostly because the model invents a message or thread ID instead of looking it up.

**Obsidian/filesystem rerun (22 Dec 2026, code 4f41b60, `results/base2-qwen3-8b-24k-obsidian-filesystem.jsonl`):** 45/65 = 69.2% (95% interval 45-91%, tasks resampled). The recorded total of the first run was also 45/65 (change 0 points, -14 to 17), but it included four false passes. Against the strict count of 41/65 = 63.1%, the change is +6.2 points (0 to 18), all from `obs-reading-01` (0/5 to 4/5) after the path-case fix. `obs-daily-01` (3/5 to 0/5) and `obs-task-01` (1/5 to 0/5) now fail where they passed by mistake. The other 10 tasks are unchanged. Same settings and seeds as the first run, so again not an independent estimate. No infrastructure errors, no other model loaded. All four `obs-reading-01` passes add a web link nobody asked for, which its check allows.

**Current base success, all pairs:** 133/200 = 66.5% (52-80%): the two reruns plus the first GitHub/Jira run (52/70 = 74.3%), whose mock did not change. The total is inside the 60-95% target; Slack/Teams alone (55.4%) is below it.

## Gaps in `EXPERIMENTS.md` to settle before it is LOCKED

**Continued in `experiment-choices.md` (22 Dec 2026)**, which turns points 1-5 into choices and adds three. The list below is kept as the original record.

Found while reviewing it on 17 Dec 2026. Nothing has been changed; the file is yours to edit. The sample-size table and the trial budget arithmetic were rechecked and are correct.

1. **Gate 2 pass rule is ambiguous.** "A drop of 10 points or more with a 95% interval that excludes zero" could mean the point estimate is ≥10, or the interval's lower bound is ≥10. These give very different pass rates. Say which.
2. **Gate 1 with group culprits.** The simple rule blames one tool. If the confirmed culprit is a pair or triple, is the rule "right" when its tool is in the group, or only when the group has one tool? Decide before seeing cases.
3. **"Most similar tool" needs a fixed measure.** Name it (for example TF-IDF cosine on name plus description, which needs no new dependency) and the text it compares, before gate 1.
4. **"Smallest group" needs a definition of minimal.** ddmin-style searches guarantee only 1-minimal (removing any one tool from the group breaks the recovery), not the globally smallest group. Exhaustive search over triples does give smallest-by-size for ≤3 tools; say which the culprit definition means.
5. **Two models, one pass.** Gate 2 passes if *either* model passes, which raises the false-pass chance. Accept it knowingly, or require the interval at 97.5% for each model.
6. **Proposed extra baselines for E2 and E4**, from `prior-art.md` section 5: Monte Carlo Shapley with task success as the value (AgentSHAP-style), and "keep only the tools the base tasks need" pruning (LOTS-style).

## Open questions

- Which small cloud model, and what spending limit?
- Who can be the second labeller?
- What should the project be called?
