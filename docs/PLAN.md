# Project Plan

**Current milestone: 6, publish** (updated 28 Dec 2026. Milestone 5 is skipped; `DECISIONS.md` row 41)

Work on one milestone at a time. Tick a box only when the check has actually passed.

## Where we are

- The harness can detect harm. With one planted decoy added to each of six tasks (five different decoys), success fell from 90% to 50%: 40 points, 95% interval 8 to 73. Calling a decoy fails the task by design (`near-duplicate-test.md`).
- **Adding a real second app caused no meaningful drop** on 40 tasks with `qwen3:8b`: 1.0 point, 95% interval -4.5 to 6.0 (`gate-results.md`).
- **Do MCP linters predict which tools a model really mixes up? Not shown.** mcp-contrast warned about 1 of 9 mixed-up cases and 4 of 14 others: -17 points, 95% interval -49 to 16 (`linter-results.md`).
- Diagnose, Repair and gate 1 are dropped. Without natural harm there is nothing real to diagnose or repair.

**Next steps, in order**

1. Milestone 6: publish. What is left is in "Waiting for you".

## What counts as success

The project succeeds if it gives a trustworthy answer that someone else can repeat, **whichever way the answer goes**.

| Level | What exists | Needs |
|---|---|---|
| **Finished** | Gate 2 and the linter study answered, raw data and a README with the main findings | Milestones 4 and 6 |
| **Better** | Also a `compare` command that others can use on their own toolsets | Milestone 5 |

If time runs short, cut milestone 5, never 6.

## Main risks

| Risk | What we do |
|---|---|
| Real tools give only one clear mix-up, so finding real confusion cannot be measured | Said openly. Real tools are used for false alarms, planted faults for detection, never added together |
| Nearly every planted fault, or almost none, is mixed up. Then there is nothing to compare | The rule "cannot be judged" in `linter-study.md` |
| We wrote both the faults and the test | The faults are older than the choice of linters and are not changed. Linter output is committed before the trials |
| Task labels come from one person | The relabelling check in milestone 2 |

## Waiting for you

Only a person can do these. The last column is the latest useful moment.

| Task | Needed by |
|---|---|
| Decide whether `obs-reading-01` should count body text only. One gate 2 pass put the book in a frontmatter tag. The study does not depend on it | Any time |
| Read 20 gate and linter study trials, after the relabelling | Before sharing widely |
| Second labeller for about 30 tasks, or relabel them yourself from 5 Jan 2027 | Before publishing |
| Try MCPJam and mcp-tef on one multi-server failure each | Only if milestone 5 is taken up again |

---

## Milestone 0: Confirm nobody has built this

*Mostly human work. No product code.*

- [x] Search papers and GitHub for delta debugging, group testing, Shapley-style attribution and ablation applied to agent toolsets. Record searches and results in `docs/prior-art.md` (17 Dec 2026; one ACM paper still unread)
- [ ] Install MCPJam and mcp-tef. Give each one real failure that involves several servers. Note where each stops helping
- [x] Read PTIM's two findings reports, and note its two harness bugs (Claude's notes are in `prior-art.md`, section 3; read by you, 28 Dec 2026)
- [x] Install Ollama, choose a tool-calling model that fits in 8 GB, and record its exact tag and digest (`qwen3:8b`, digest `500a1f067a9f`, confirmed by you on 22 Dec 2026; at 24K about 15% runs on the CPU)
- [x] Write the outcome in `DECISIONS.md`: continue, or switch to alternative B (row 36; decided by gate 2, not by the search)

**Stop if** an existing project already finds the responsible tools and verifies fixes across several servers.

---

## Milestone 1: One trial, end to end

*The smallest working slice.*

- [x] Project set up with `uv`, `ruff` and `pytest`
- [x] One mock MCP server with 3–4 tools and resettable fake data (`src/mock_servers/issues.py`, 4 tools)
- [x] Toolset snapshot with a stable hash (`toolsets/issues.json`)
- [x] Fake model client for tests, and an Ollama client
- [x] Runner that records trials as JSONL and can resume
- [x] Final-state check in code (also fails any change outside the checked paths)
- [x] 3 sample tasks, drafted by Claude, `verified: false` (practice only; not used in any experiment)

**Accepted when**

- [x] Tests pass with no model running (34 passed, 17 Dec 2026)
- [x] 3 tasks × 5 repeats run on the local model and produce 15 valid records (21 Dec 2026, `results/timing-m1-qwen3-8b-16k.jsonl`)
- [x] Stopping and restarting a run neither repeats nor loses trials (tested with the fake model, including a line cut short mid-write)
- [x] An oversized toolset is refused with a clear message (before any model call)
- [x] Seconds per trial are measured and written in `DECISIONS.md`
- [x] I have read all 15 raw outputs myself (28 Dec 2026)

---

## Milestone 2: Tasks and toolsets for the gates

- [x] Mock servers using real tool definitions, with source and licence recorded: 3 mocks holding the definitions of 6 real servers (`definitions/`). *The first plan said 4–5 mock servers; you chose three pairs in `DECISIONS.md` row 18*
- [x] Base toolsets and overlapping added toolsets that fit the model's context (24K, `DECISIONS.md` row 29)
- [x] 40 tasks across at least 8 families and all four kinds (`tasks/dev/<pair>/`)
- [x] Every pair task checked and marked verified **by me** (40 of 40, 22 Dec 2026)
- [ ] A second person has labelled about 30 tasks independently, with agreement recorded. If nobody is available, I relabel them after two weeks and say so
- [x] Planted faults covering every type in `EXPERIMENTS.md` (all three pairs, `docs/planted-faults.md`; coverage is tested)
- [x] Paired comparison with a confidence interval, tested against known values (`workbench compare`, `tests/test_compare.py`)
- [x] The base tools keep the same relative order when the second app is added (tested on all three pairs)

**Accepted when**

- [x] Base success on the local model is between 60% and 95% (66.5% over all pairs, 95% interval 52-80%; `DECISIONS.md` row 30)
- [x] A planted near-duplicate produces a measurable drop, which shows the harness can detect harm (40 points, 95% interval 8-73; `docs/near-duplicate-test.md`)
- [x] `EXPERIMENTS.md` is marked LOCKED and committed (by you, 22 Dec 2026)

---

## Milestone 3: Run the gates

**Gate 2 first**

- [x] Exact commands and time written down and approved by you before the start
- [x] 40 tasks × 5 repeats × base and added, both fresh, in one session with no other work on the GPU (400 trials, 82 minutes)
- [x] Raw outputs read: at least 20 failed and 10 successful trials (by Claude; your own reading is still open, see "Waiting for you")
- [x] Passing trials replayed and checked for false passes (one found; it does not change the result)
- [x] The second model, if the rules call for it: not needed, the result is a clear fail
- [x] `docs/gate-results.md` states the result, the decision and the limits

**Then gate 1, only if gate 2 passed and there are enough natural failing cases**

- [ ] Time budget recalculated. At the measured speed the planned 15,000–20,000 trials take about 71–94 hours, not the 13–33 first assumed
- [ ] Gate 1 run and written up, or recorded as not passed for lack of cases

### STOP. Decide with me before continuing.

| Result | Next |
|---|---|
| Both gates pass | Milestones 4, 5, 6, 7 |
| Gate 2 passes, gate 1 fails or cannot be run | Milestones 4, 6, 7. Skip Diagnose |
| Gate 2 does not pass | Alternative B, then milestones 4 and 7. Rewrite this plan |

---

**Decided 23 Dec 2026:** gate 2 did not pass, so alternative B. The plan below replaces the old milestones 4 to 7.

---

## Milestone 4: Linter study

- [x] Checked that linters can read saved definitions without starting a server (source and README read only, 23 Dec 2026)
- [x] The checks and mocks repaired (`DECISIONS.md` row 37), with all recorded gate 2 outcomes unchanged
- [x] `docs/linter-study.md` approved by you and committed, before any linter runs (23 Dec 2026)
- [x] The seven changed tasks approved again by you (23 Dec 2026)
- [x] Linters installed outside the project at fixed versions, their raw output committed (`results/linters/`, 23 Dec 2026, before any trial)
- [x] 690 trials run, mix-ups counted in code, at least 30 trials read (40 read by Claude, 23 Dec 2026)
- [x] Result, intervals and limits written up (`docs/linter-results.md`)

**Accepted when** the write-up answers the question with the rules fixed beforehand, including "cannot be judged" if that is the answer.

## Milestone 5: Compare for others (skipped, 28 Dec 2026)

The measuring part exists (`workbench run`, `workbench compare`). Missing: one command that runs both sides, a static HTML report, and instructions for bringing your own toolset and tasks. *Done when* a stranger can compare two toolsets by following the README alone.

## Milestone 6: Publish

- [x] One command recomputes the main published numbers from the raw trials and checks them (`workbench reproduce`, tested)
- [x] Raw data, `LICENSE` (MIT) and the notices for copied definitions are in place (`LICENSING.md`)
- [x] README leads with the main findings
- [x] Short write-up with limits and surprises, saying that Claude wrote the code and drafted the tasks, and that you verified the labels (`docs/write-up.md`)
- [x] The README steps work from a fresh copy, including one real run of 5 trials (28 Dec 2026, on the same computer; not tried on another one)
- [x] You have read the write-up and some raw trials (the 15 practice trials, 28 Dec 2026)
- [ ] About 30 tasks relabelled by a person, and the agreement written up (an AI cross-check on 28 Dec 2026 agreed on 30 of 30; it does not count as this check)

## Dropped

- **Diagnose** (needed gate 1, which needed natural failing cases) and **Repair** (needed gate 2).

## Parked ideas

Do not build these without a decision: CI action, automatic re-testing when servers change, testing with tool search enabled, schema simplification, importing OpenTelemetry traces.
