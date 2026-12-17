# Prior Art: Finding the Tools That Break an Agent

**Date:** 17 December 2026
**Milestone:** 0, first check
**Question:** Has anyone already built a way to (a) search an agent's multi-server toolset for the tools whose *presence* causes task failures, confirm them with fresh runs, and (b) prove the smallest fix on unseen tasks?

**Short answer: not found.** Several projects cover one piece each. None does the search for the cause, and none tests reorder, rename or hide fixes with statistics. The milestone 0 stop condition is **not** triggered by this search. Two items found today change the plan, though: see "What this changes" at the end.

Tags as in `RESEARCH.md`: **[V]** read on the source page (sometimes through an extract, noted), **[I]** my inference, **[?]** not checked.

---

## 1. Searches run

All on 17 December 2026, through a web search tool. Pages were then fetched and read.

| # | Query | Useful results |
|---|---|---|
| 1 | delta debugging LLM agent toolset which tool causes failure ablation | ACM "Delta Debugging for LLM-integrated Systems", DoVer, CausalFlow, DeFA, AgentDebugX, IMMUNE |
| 2 | group testing MCP tools culprit tool selection failure attribution | MCP-Atlas, Braintrust guide; nothing applying group testing to tools |
| 3 | Shapley value attribution tools LLM agent tool contribution arXiv | **AgentSHAP**, SkillShapley, ShapleyFlow, HiveMind |
| 4 | github "tool interference" MCP bisect toolset minimal fix verify | Only host bugs (name collisions, schema drops); no toolset bisect tool |
| 5 | leave-one-out tool removal … distractor tools which tool responsible LLM 2026 | **LOTS** (arXiv 2609.34151), ToolDelete |
| 6 | AIRun failure-driven MCP tool evolution arXiv 2612.21382 | The search found nothing under this ID; not followed up [?] |
| 7 | adaptive group testing noisy tests … stochastic delta debugging | Classical noisy group testing theory only (Scarlett; Teo and Scarlett; GROTESQUE) |
| 8 | toolset optimization MCP rename hide tool description rewrite verified held-out tasks regression | **toolsmith**, **AT-AT** (Netflix), mcp-tool-checker |
| 9 | ddmin OR "delta debugging" tools "tool list" agent minimal subset harmful tools github 2026 | **AgentXRay**, patchmin, probabilistic delta debugging (arXiv 2408.04735) |
| 10 | "tool-crowding" … harmful tool identification counterfactual removal paired bootstrap | Microsoft tool-space interference talk; confusable-pair survey; nothing new |

**Limits of the search.** Web search only, English only, one day. I did not search Google Scholar or Semantic Scholar directly. I did not check citation graphs. The ACM paper in row 1 returned HTTP 403 and is **unread**.

---

## 2. What I read

### Closest to Diagnose (finding the cause)

| Work | What it does [V] | Gap against our Diagnose [I] |
|---|---|---|
| **AgentSHAP**, arXiv [2512.12597](https://arxiv.org/abs/2512.12597), Horovicz (Fiverr Labs), Dec 2025, v1 only | Monte Carlo Shapley value for each tool. Runs the agent on tool subsets. Value = cosine similarity between the subset's answer and the full-toolset answer (text embeddings). API-Bank, GPT-4o-mini, 3–8 tools, about 130 calls for 8 tools. Code: [TokenSHAP](https://github.com/GenAISHAP/TokenSHAP) | Measures how much the answer *depends* on a tool, not whether a tool *causes failure*. No task success, no harmful tools, no fixes, very small samples |
| **LOTS**, arXiv [2609.34151](https://arxiv.org/abs/2609.34151), Zhang et al., Sep 2026 | Scores each tool by the log-likelihood change of the model's own output when that tool's evidence is removed; keeps the top K tools. Fit and eval splits (e.g. 80 fit / 320 eval requests per task). Example: Qwen2.5-7B, keep all 69.6 → LOTS 82.9 on its TGB benchmark (7 task tools + 8 distractors). Greedy decoding | Ranks *usefulness*, not harm, and needs log-likelihoods. Its only fix is pruning or shortening documentation. No repeats or confidence intervals. Not MCP or multi-server. Extract: first ~40k characters read verbatim, rest summarised |
| **AgentXRay**, [github](https://github.com/yash-mishraa/AgentXRay), Apache-2.0, last commit 29 Oct 2026, 0 stars | Black-box ddmin over "candidate directives" (prompt instructions, schema edits, environment flags). Returns a 1-minimal failing subset. User supplies a pass/fail oracle | Searches directives, not toolset tools. Built-in testbeds are deterministic; the README says live LLMs *would need* repeated trials and Wilson intervals, but does not show this implemented. No fixes, no MCP |
| **DoVer**, arXiv [2512.06749](https://arxiv.org/abs/2512.06749), Ma et al. (Microsoft), v3 Jan 2026 | Treats a failure explanation as a hypothesis, edits messages or plans, replays, accepts if ≥2 of 3 reruns succeed | Intervenes on messages and plans, not on which tools are visible. No subset search, no held-out set, no intervals |
| ACM "Delta Debugging for LLM-integrated Systems", [10.1145/3786583.3786854](https://dl.acm.org/doi/10.1145/3786583.3786854) | **Unread (403).** Search snippet: binary-partition delta debugging over LLM *input fragments* | [?] Read the full text before claiming novelty in public |
| PTIM, see section 3 | Measures the effect of *adding* each candidate tool | Measures; does not search for a cause |

### Closest to Repair (proving a fix)

| Work | What it does [V] | Gap against our Repair [I] |
|---|---|---|
| **AT-AT**, arXiv [2610.34679](https://arxiv.org/abs/2610.34679), Netflix, Oct 2026, workshop paper. Code: Netflix-Skunkworks/agent-tool-opt-core (not fetched) | A coding agent reads traces and edits tool descriptions (and, when allowed, implementations). 30 trials per held-out task, paired permutation tests, task-cluster bootstrap CIs. τ²-bench: Telecom +7.25 points (significant); Airline and Retail not significant, Retail slightly worse. Three production MCP servers: fewer tool errors on all, more held-out passes on one | **The strongest statistical design in this area; reuse its reporting style.** Attribution is an LLM reading traces, not a removal search. No reorder, rename or hide. Each server optimised separately, not a combined toolset |
| **toolsmith**, [github](https://github.com/kayne-lee/toolsmith), MIT, 0 stars, "under active development" | Proxy that overlays rewritten descriptions, tightened schemas and macro tools on one MCP server; keeps a change only if held-out selection accuracy rises | One server. No intervals or repeats stated. No causal search. Uses `claude-opus-5` for scoring (unclear whether as a judge) |
| **mcp-tool-checker**, [github](https://github.com/fred-abrahamson/mcp-tool-checker), MIT, 1 commit | Scores the first tool call per task for one server snapshot against another | Measurement only, one call per task, no statistics |
| MCPJam description experiments | See `RESEARCH.md` section 4: rewrite one description, run side by side, report CI. Behind a feature flag | One description, one server |

### Background, not competitors

- Noisy adaptive group testing: [Scarlett 2018](https://arxiv.org/abs/1803.05099), [Teo and Scarlett 2021](https://arxiv.org/abs/2106.12193), [GROTESQUE](https://arxiv.org/abs/1307.2811). This is the theory for "find a few defective items with noisy tests". Our Diagnose is a case of it, with two extra problems: tests are *expensive* (dozens of model calls each), and culprits can *interact*. [V for the abstracts; the fit is I]
- Probabilistic delta debugging, [arXiv 2408.04735](https://arxiv.org/pdf/2408.04735). Not read beyond the title [?].
- Zeller's ddmin guarantees only a **1-minimal** result: removing any one remaining element fixes the failure. A smaller set may exist ([TSE 2002](https://www.cs.purdue.edu/homes/xyzhang/fall07/Papers/delta-debugging.pdf)). Our "culprit" definition should say which kind of minimal it means [I].

---

## 3. PTIM: findings reports and harness bugs

Repository: [suryanshu-singh/ptim](https://github.com/suryanshu-singh/ptim), MIT, one commit dated 30 Sep 2026. [V]

**The two reports**

1. [`docs/PTIM_Stage_0_5_Findings.md`](https://github.com/suryanshu-singh/ptim/blob/main/docs/PTIM_Stage_0_5_Findings.md): two runs of the same harness. Run 1: 6 families, 30 candidate tools, 2,700 calls, 150 errors, $2.09. Run 2: 8 families, 64 candidates, 9,000 calls, 0 errors, about $7.14. Model `claude-haiku-4-5`, Batch API, thinking off.
2. [`docs/PTIM_Cross_Server_Collision_Findings.md`](https://github.com/suryanshu-singh/ptim/blob/main/docs/PTIM_Cross_Server_Collision_Findings.md): a separate study. 2,000 calls, $4.27. Real definitions from Brave, Tavily, Exa, Slack and Discord servers on a backbone of 15 or 45 unrelated tools.

**The two harness bugs** (both in the Stage 0.5 report, both affecting Run 1)

| Bug | What happened | Effect | Fix |
|---|---|---|---|
| 1. Malformed names | A synonym table mapped "search" to "look up", and the name builder inserted it unsanitised: `look up_flights` | The API rejected the names: exactly the 150 errors in Run 1 (2 candidates × 75 calls) | Strip spaces when building names |
| 2. Every field required | Every schema field, including optional ones, was marked required, so the model "correctly" declined and asked for missing details | The calendar family scored 2.7% at *baseline*, which looked like confusion but was the harness | Per-tool `required_fields`; task prompts rewritten with concrete dates and IDs |

**Correction to `RESEARCH.md`.** It says PTIM found both bugs by reading raw outputs. The report says that only of bug 2 ("inspecting the actual response text, not just the parsed tool_use/none distribution"). It does not say how bug 1 was found. [V]

**Other details that matter here**

- 53 of 64 candidates gave *exactly zero* change over 125 paired samples each. Of the 11 with any effect, 8 were near-duplicates. Largest drop −20.0 points. [V]
- Similarity features predicted harm poorly: best R² 0.084. [V]
- Cross-server study: tool order was **not** counterbalanced ("later-added servers are also later in the tool list"), so its strong preferences (Tavily over Brave 96–98%, Discord over Slack 96%) may be list position. [V for the quote; the reading is I]
- PTIM named no culprit and did not try to explain why each harmful tool hurt. [V]

**Lessons for our harness [I]**

1. Validate every visible tool name against the strictest provider's name rules before a run, and fail loudly.
2. Copy `required` from the real schema exactly; never generate it.
3. Store the model's **raw response text** with each trial, not only the parsed calls. Bug 2 was invisible in parsed data. (Added to the trial record in `SPEC.md`.)
4. Treat a very low base success for one family as a harness suspect first.

---

## 4. Verdict on novelty [I]

| Piece | Status after this search |
|---|---|
| Measuring that an added tool hurts | Done (PTIM, LOTS, ToolChoiceConfusion) |
| Per-tool attribution | Done in weaker forms: AgentSHAP (similarity, not failure), LOTS (likelihood, not failure) |
| ddmin-style subset search over agent configuration | Done for prompt directives in deterministic testbeds (AgentXRay) |
| **Subset search over visible tools, with task success as the oracle, noisy tests and fresh-run confirmation** | **Not found** |
| Description-rewrite fixes with proper statistics | Done (AT-AT) |
| Hiding tools as a fix, checked on held-out data | Partly done: LOTS prunes on fit data and evaluates on separate data, single-server, greedy decoding |
| **Comparing reorder, rename, rewrite and hide as fixes on a multi-server toolset, smallest first, with regression checks** | **Not found** |

The gap is real but narrower than `RESEARCH.md` suggested. Everyone working in this space lists the same pieces; nobody I found has combined the search for the cause with a statistical check. That is consistent with Gate 1's worry: if the cause is usually obvious, nobody needs the search.

## 5. What this changes

These are proposals; nothing in `EXPERIMENTS.md` has been changed.

1. **Add a Shapley-style baseline to E2.** AgentSHAP's Monte Carlo Shapley, with *task success* as the value instead of similarity, is an obvious method a reviewer will ask about. Diagnose should beat it on cost or accuracy, as well as the simple rule and exhaustive testing.
2. **Add pruning as a Repair baseline.** LOTS reports large gains just from keeping the top-K tools. Repair's "hide a tool" option should be compared against "keep only the tools the base tasks need".
3. **Copy AT-AT's reporting**: trials per held-out task, paired permutation test plus task-cluster bootstrap interval, and declines reported alongside gains.
4. **Read the ACM delta-debugging paper** (library access or the author's copy) before calling the search new in public.

## 6. Still to do for milestone 0 (needs you)

- Install MCPJam and mcp-tef and try one real multi-server failure with each.
- Read PTIM's two reports yourself (links above). My notes are a summary, not a substitute.
- Choose and record the local model. See the note in `DECISIONS.md`: the installed `qwen3.5:9b` is 6.6 GB and is already partly on the CPU at 16K context on this card.
- Decide: continue or switch to alternative B.
