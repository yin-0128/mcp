# Project Plan

**Current milestone: 3, stopped at gate 2 for your decision** (updated 23 Dec 2026. Gate 2 is a clear fail. One milestone 2 item is still open: the second labeller)

Work on one milestone at a time. Tick a box only when the check has actually passed.

## Where we are

- The harness can detect harm. With one planted decoy added to each of six tasks (five different decoys), success fell from 90% to 50%: 40 points, 95% interval 8 to 73. Calling a decoy fails the task by design (`near-duplicate-test.md`).
- `qwen3:8b` completes 66.5% of the 40 tasks when it sees only the right app.
- **Adding a real second app caused no meaningful drop** on these tasks: 1.0 point, 95% interval -4.5 to 6.0. Gate 2 is a clear fail (`gate-results.md`).
- Lead for later, not a finding: three Teams tasks went to Slack in all 15 trials, but they fail without Slack too, so the gate could not count them.

**Next steps, in order**

1. You read the result and a few raw trials, and we decide. The locked rule says: switch to alternative B.
2. The fixes held back during the gate: extra writes that a check misses, bad arguments counted as harness faults, and five loose tasks (`DECISIONS.md` row 35). You approve the changed tasks again.
3. This plan is rewritten for the direction you choose.

## What counts as success

The project succeeds if it gives a trustworthy answer that someone else can repeat, **whichever way the answer goes**.

| Level | What exists | Needs |
|---|---|---|
| **Finished** | Gate 2 answered, `compare` usable by others, raw data and a README with the main finding | Milestones 3, 4, 7 |
| **Better** | Also a fix that holds on unseen tasks | Milestone 6, if gate 2 passes |
| **Unlikely** | Also an automatic search for the responsible tools | Milestone 5, if gate 1 passes |

Milestone 7 is part of "finished", not an extra. If time runs short, cut 5 first, then 6, never 7.

## Main risks

| Risk | What we do |
|---|---|
| Real servers cause little or no harm. Likely enough to plan for: most prompts name the app, and in another project 53 of 64 added tools changed nothing (`prior-art.md`) | A clear "no" is a result. Alternative B reuses the same harness |
| Gate 2 ends unclear, which is common if the true drop is 4-10 points | The "unclear" rule in `EXPERIMENTS.md`: try the second model, never change the rules |
| Gate 1 cannot be passed: it needs 15 natural failing cases, and we can have at most 8 per model | Decided on 22 Dec 2026: keep the rule, and expect to drop Diagnose |
| 17 of the 40 tasks can hardly show harm: 11 never succeed and 6 need no tool | The result on the other 23 tasks is reported too, as named in advance; tasks are not changed now |
| Task labels come from one person | The relabelling check in milestone 2 |

## Waiting for you

Only a person can do these. The last column is the latest useful moment.

| Task | Needed by |
|---|---|
| Read some raw outputs yourself: the 15 practice trials, then a few gate trials | Now, before we decide on gate 2 |
| Second labeller for about 30 tasks, or relabel them yourself from 5 Jan 2027 | Before publishing |
| Try MCPJam and mcp-tef on one multi-server failure each | Before milestone 4: it is the check that nobody has built this |
| Read PTIM's two reports | Before publishing |

---

## Milestone 0: Confirm nobody has built this

*Mostly human work. No product code.*

- [x] Search papers and GitHub for delta debugging, group testing, Shapley-style attribution and ablation applied to agent toolsets. Record searches and results in `docs/prior-art.md` (17 Dec 2026; one ACM paper still unread)
- [ ] Install MCPJam and mcp-tef. Give each one real failure that involves several servers. Note where each stops helping
- [ ] Read PTIM's two findings reports, and note its two harness bugs (Claude's notes are in `prior-art.md`, section 3; tick after reading them yourself)
- [x] Install Ollama, choose a tool-calling model that fits in 8 GB, and record its exact tag and digest (`qwen3:8b`, digest `500a1f067a9f`, confirmed by you on 22 Dec 2026; at 24K about 15% runs on the CPU)
- [ ] Write the outcome in `DECISIONS.md`: continue, or switch to alternative B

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
- [ ] I have read all 15 raw outputs myself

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

## Later milestones

Outlines only. Detail each one after the gate decision.

**4. Compare.** The measuring part exists (`workbench run`, `workbench compare`). Missing: one command that runs both sides, a static HTML report, and instructions for bringing your own toolset and tasks. *Done when* a stranger can compare two toolsets by following the README alone.

**5. Diagnose.** *Only if gate 1 passes.* Group search for culprits. It must beat the simple rule on accuracy and exhaustive testing on cost. Otherwise remove it.

**6. Repair.** *Only if gate 2 passes; without natural harm there is nothing real to repair.* Four fix types, smallest first. Write the new held-out tasks first, from families not used before, and test fixes on them once. The first plan says 40; every one needs your check, so confirm the number before starting. *Done when* at least one natural failure has a fix that holds on held-out tasks, or "no safe fix found" is reported with the data.

**7. Publish.** One-command reproduction, raw data, a README that leads with the main finding, and a short write-up covering limits and surprises. Add a `LICENSE` and the notices for copied definitions (`LICENSING.md`). Say in the write-up that Claude wrote the code and drafted the tasks, and that you verified the labels.

**Alternative B, if gate 2 does not pass.** *Do MCP linters predict real tool-selection failures?* Compare a linter's warnings with measured harm. Natural pairs alone may give too few failures to predict, so include the 25 planted faults and report them separately. Check that the linter can be run on saved definitions only, without executing a third-party server, before committing to this.

## Parked ideas

Do not build these without a decision: CI action, automatic re-testing when servers change, testing with tool search enabled, schema simplification, importing OpenTelemetry traces.
