# Project Plan

**Current milestone: 1** (started 17 Dec 2026 at your request; milestone 0 items 2–5 are still open)

Work on one milestone at a time. Tick a box only when the check has actually passed.

---

## Milestone 0: Confirm nobody has built this

*Mostly human work. No product code.*

- [x] Search papers and GitHub for delta debugging, group testing, Shapley-style attribution and ablation applied to agent toolsets. Record searches and results in `docs/prior-art.md` (17 Dec 2026; one ACM paper still unread)
- [ ] Install MCPJam and mcp-tef. Give each one real failure that involves several servers. Note where each stops helping
- [ ] Read PTIM's two findings reports, and note its two harness bugs (Claude's notes are in `prior-art.md`, section 3; tick after reading them yourself)
- [ ] Install Ollama, choose a tool-calling model that fits in 8 GB, and record its exact tag and digest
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
- [x] 3 sample tasks, drafted by Claude, all `verified: false` until you review them

**Accepted when**

- [x] Tests pass with no model running (34 passed, 17 Dec 2026)
- [x] 3 tasks × 5 repeats run on the local model and produce 15 valid records (21 Dec 2026, `results/timing-m1-qwen3-8b-16k.jsonl`)
- [x] Stopping and restarting a run neither repeats nor loses trials (tested with the fake model, including a line cut short mid-write)
- [x] An oversized toolset is refused with a clear message (before any model call)
- [x] Seconds per trial are measured and written in `DECISIONS.md`
- [ ] I have read all 15 raw outputs myself

---

## Milestone 2: Tasks and toolsets for the gates

*Expect this to take longer than the code.*

- [ ] 4–5 mock servers using real tool definitions, with source and licence recorded
- [ ] Base toolsets and overlapping added toolsets that fit the model's context
- [x] 40 tasks across at least 8 families and all four kinds (pair tasks in `tasks/dev/<pair>/`, drafts until verified)
- [ ] Every task checked and marked verified **by me**
- [ ] A second person has labelled about 30 tasks independently, with agreement recorded. If nobody is available, I relabel them after two weeks and say so
- [x] Planted faults covering every type in `EXPERIMENTS.md` (Slack/Teams, `docs/planted-faults.md`; coverage is tested)
- [x] Paired comparison with a confidence interval, tested against known values (`workbench compare`, `tests/test_compare.py`)

**Accepted when**

- [x] Base success on the local model is between 60% and 95% (66.5% over all pairs, 95% interval 52-80%; `DECISIONS.md` row 30)
- [x] A planted near-duplicate produces a measurable drop, which shows the harness can detect harm (40 points, 95% interval 8-73; `docs/near-duplicate-test.md`)
- [ ] `EXPERIMENTS.md` is marked LOCKED and committed

---

## Milestone 3: Run the gates

- [ ] Time budget recalculated from measured speed
- [ ] Gate 2 run and written up
- [ ] Gate 1 run and written up, if gate 2 passed
- [ ] Raw outputs read by hand, as the protocol requires
- [ ] `docs/gate-results.md` states the result, the decision and the limits

### STOP. Decide with me before continuing.

| Result | Next |
|---|---|
| Both gates pass | Milestones 4, 5, 6, 7 |
| Gate 2 passes, gate 1 fails | Milestones 4, 6, 7. Skip Diagnose |
| Gate 2 fails | Alternative B: do linters predict failures? Rewrite this plan |

---

## Later milestones

Outlines only. Detail each one after the gate decision.

**4. Compare.** Turn the gate harness into a clean command with a static report.

**5. Diagnose.** *Only if gate 1 passes.* Group search for culprits. It must beat the simple rule on accuracy and exhaustive testing on cost. Otherwise remove it.

**6. Repair.** Four fix types, smallest first. Write 40 new held-out tasks first, from families not used before. Test fixes on them once.

**7. Publish.** One-command reproduction, raw data, a README that leads with the main finding, and a short write-up covering limits and surprises.

## Parked ideas

Do not build these without a decision: CI action, automatic re-testing when servers change, testing with tool search enabled, schema simplification, importing OpenTelemetry traces.
