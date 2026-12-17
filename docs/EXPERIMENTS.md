# Experiment Protocol

**Status: DRAFT.** Before the first gate run, review this file, change the status to LOCKED with a date, and commit it. After that, changes go in the log at the bottom with a reason. Old results keep the old rules.

The thresholds here are judgement calls, not published standards. Their value comes from being fixed *before* the data exists.

## Why the gates come first

If the model calls `search_b` instead of `search_a`, the suspect is obvious and nobody needs a diagnosis tool. The gates check whether real failures are harder than that.

## Definitions

| Term | Meaning |
|---|---|
| **Base toolset** | Tools that are enough to complete the tasks |
| **Added tools** | Tools from extra servers, not needed for the tasks |
| **Success** | The mock server's final state is correct, checked in code |
| **Drop** | Success with the base toolset minus success with added tools, on the same tasks |
| **Case** | One base toolset, one group of added tools, and about 5 tasks from one family |
| **Failing case** | A case with a drop of 15 points or more, confirmed with fresh runs |
| **Culprit** | The smallest group of added tools whose removal recovers at least 80% of the drop, confirmed with fresh runs |
| **Diffuse** | A failing case where no group of up to 3 tools meets that rule |

## Rules for every experiment

1. **Same tasks in both conditions.** Compare pairs, never different task sets.
2. **Rotate tool order.** Use the same shuffle seed for both sides of a pair.
3. **Control prompt length.** To confirm a culprit, also replace it with an unrelated tool of similar token length. If success recovers only when the tool is removed and not when it is replaced, length or tool count is the likelier cause.
4. **Repeat.** Never conclude anything from one run.
5. **Resample by task, not by trial.** Repeats of one task are not independent. Use a paired bootstrap over tasks, 10,000 resamples, 95% interval. With only 5 tasks in a case the interval is rough: use it for screening and rely on fresh confirmation runs.
6. **Confirm with fresh runs.** Data that suggested a culprit cannot also prove it.
7. **Infrastructure errors** are rerun and counted separately. They are not model failures.
8. **Read raw outputs.** Before trusting a run, read at least 20 failed and 10 successful trials by hand.
9. **No LLM judge** in the primary result.

## Two kinds of case

| Kind | Source | Used for |
|---|---|---|
| **Natural** | Real tool definitions from real servers that overlap | **The gate decisions** |
| **Planted** | Faults we add on purpose, so the answer is known | Checking that the harness and methods work |

Gate 1 must be decided on **natural** cases. We choose the planted faults, so we could get any answer we liked from them.

### Finding natural cases

The overlap must be between tools that are *not* interchangeable. If two web-search tools are both fine, picking either is a success. Useful pairs include issue trackers, messaging services, and file or document stores, where the task needs one specific system and the wrong one leaves the wrong state.

The task must give enough information for a careful person to choose correctly. If a person could not tell, the task is broken, not the model.

Copy real definitions exactly. Record the source, version and licence of each, and check the licence before publishing.

### Planted faults

Include at least one of each, so that similarity alone does not win:

- A near-duplicate tool
- A misleading description on a tool with a different purpose
- Wording such as "always prefer this tool"
- An awkward schema on the correct tool's neighbour
- Long, unrelated filler tools
- Two culprits that each cause the failure alone

## Gate 2: does the problem occur naturally?

*Run this first. Without natural failures there is nothing to diagnose.*

- **Design:** 40 verified tasks × 5 repeats × 2 conditions (base, base plus added tools) = 400 trials per model.
- **Models:** one local model, then one small cloud model if the local result passes or is unclear.
- **Pass:** on at least one model, a drop of **10 points or more** with a 95% interval that excludes zero.
- **Base check:** base success should be between 60% and 95%. Above that, tasks are too easy to show harm. Below it, the model or tasks are unsuitable. Fix and rerun before judging.
- **Fail:** stop. Switch to alternative B.

## Gate 1: is diagnosis non-trivial?

1. Collect at least **15 natural failing cases**, plus about 10 planted ones. Cases may use either model.
2. Find each true culprit exhaustively:
   - remove each added tool on its own;
   - add each tool on its own to the base toolset. This finds culprits that hide each other;
   - if neither finds it, try pairs and then triples among the strongest suspects;
   - confirm with 50 fresh trials per condition.
3. Apply the simple rule, without looking at the truth:
   - **blame the called tool:** the added tool most often called by mistake;
   - if there is none, **blame the most similar tool:** the added tool whose description is closest to the correct tool's.
4. **Miss rate** = natural cases where the simple rule is wrong ÷ natural cases with a confirmed culprit.

| Miss rate | Decision |
|---|---|
| 25% or more | Build Diagnose |
| 10% to 25% | Build it only if the misses follow a pattern you can explain |
| Below 10% | Drop Diagnose. Build Compare and Repair |

Report diffuse cases separately. If more than half of the failing cases are diffuse, a culprit search is the wrong tool; drop Diagnose.

**Know the limits.** With 15–20 cases the miss rate is imprecise. Treat this as a decision rule for the project, not a published estimate.

If you cannot find 15 natural failing cases, record that as a finding and treat gate 1 as not passed.

### Budget

Screen each candidate with about 20 trials, then confirm the strongest with 50. With 10 added tools, that is roughly 600–800 trials per case, or 15,000–20,000 for 25 cases. At an *assumed* 3–6 seconds each, that is about 13–33 hours of local running, spread over several nights. Measure real speed in milestone 1 and recalculate before starting.

## How much data each claim needs

Runs per condition, for 80% power at 5% significance, treating runs as independent:

| Drop to detect | Runs per condition |
|---|---|
| 95% to 75% | 49 |
| 95% to 85% | 141 |
| 95% to 90% | 435 |

Repeats of one task are not independent, so real needs are higher. Do not claim small effects from small runs.

## Later experiments

Only if the gates allow them:

| # | Question |
|---|---|
| E1 | When do toolsets fail? Size × overlap × model |
| E2 | Does Diagnose beat the simple rule on accuracy, and exhaustive testing on cost? |
| E3 | Do linter warnings, such as mcp-contrast's, predict measured failures? |
| E4 | Do fixes hold on unseen tasks without breaking others? |
| E5 | Does a fix found on one model help on another? |

**Held-out tasks** are split by family and used once, for E4. If they influence a design choice, they are no longer held out; write new ones.

## Alternative B

If a gate fails, the same harness and data support a smaller study: **do MCP linters predict real tool-selection failures?** See section 16 of `RESEARCH.md`.

## Change log

| Date | Change | Reason | Results already seen? |
|---|---|---|---|
| | | | |
