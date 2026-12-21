# MCP Toolset Workbench: Concept Research and Validation

**Date:** 16 December 2026
**Decision: REFINE.** The problem is real, but the original concept is mostly built or published already. A narrower version is worth building if it passes a three-week test first.

> **Read as background (note added 22 Dec 2026).** This is the state of the idea before any code. Where it differs from `EXPERIMENTS.md`, `SPEC.md`, `PLAN.md` or `DECISIONS.md`, follow those. Its assumptions about speed (3-6 seconds a call) and about a 32K context on an 8 GB card did not hold when measured; see `DECISIONS.md`.

**How to read the claims**

| Tag | Meaning |
|---|---|
| **[V]** | Verified: the statement comes from the source itself (paper, spec, repository or vendor page), read in full or as an extract |
| **[S]** | Secondhand: reported by another source that I read; check the original before you cite it |
| **[I]** | My interpretation or recommendation |
| **[?]** | Unresolved |

Most arXiv items are preprints, so treat single-paper numbers as provisional. Repository facts come from copies I cloned on 16 December 2026.

---

## 1. Executive Summary

**What you proposed.** A platform that analyses MCP servers, tests tool selection, diagnoses "tool interference" and recommends better toolsets.

**What I found**

1. **The problem is real but uneven.** It is concentrated in weaker models and near-duplicate tools. In one 9,000-call experiment, 53 of 64 added tools changed nothing at all [V]. In another, Claude Sonnet 4 scored 1.00 with 100 tools exposed, while Claude 3.5 Haiku scored 0.48 [V].
2. **"Tool interference" is not a new idea.** Microsoft Research named it in September 2025 [V]. At least two public GitHub projects already run controlled interference experiments [V].
3. **Every block of your original plan has an existing open-source equivalent.** Overlap detection has at least six linters. Selection testing has MCPJam, mcp-eval and Stacklok's mcp-tef. Rewrite-then-retest exists in MCPJam's code behind a feature flag [V].
4. **One useful gap remains.** Existing tools either *warn* about suspicious pairs without running a model, or *report* that a test failed. I found none that searches a toolset for the tools responsible, then proves the smallest fix on unseen tasks.

**What to build instead [I]**

> A test workbench for people who assemble agents from several MCP servers. It tells you whether a toolset change broke your agent, finds which tools caused it, and proves the smallest fix on tasks it has not seen.

Think of it as `git bisect` for toolsets.

**The main risk.** In simple cases the culprit may be obvious: it is the tool the model called by mistake. If that rule explains nearly every failure, the bisect feature is worthless. Section 13 puts this test first, before you build anything large.

---

## 2. Current MCP Ecosystem

### Official protocol

The current specification is **2026-07-28** ([changelog](https://modelcontextprotocol.io/specification/2026-07-28/changelog)). Many tutorials describe the older design. These changes matter to this project [V]:

| Change | Consequence for you |
|---|---|
| The protocol is stateless. The `initialize` handshake and `Mcp-Session-Id` are gone (SEP-2575, SEP-2567) | Support both old and new servers through an official SDK. Do not hand-write the protocol layer |
| `tools/list` no longer varies per connection | A toolset can be captured as a stable snapshot |
| Servers SHOULD return tools in a deterministic order | Helps reproducibility. It is a "should", so record the order yourself |
| `ttlMs` and `cacheScope` are required on list results (SEP-2549) | You can tell when a snapshot may be stale |
| Input schemas may use any JSON Schema 2020-12 keyword (SEP-2106) | Some schemas will not convert cleanly to every model's tool format |
| Roots, Sampling and Logging are deprecated (SEP-2577) | Do not build on them |
| Trace-context conventions for OpenTelemetry are documented (SEP-414) | Useful later, not for the MVP |

### Official extensions

MCP Apps is listed as stable; Tasks, Events, Skills and Server Cards as beta ([DEV Community, Dec 2026](https://dev.to/agentiknet/the-real-map-of-mcp-extensions-4-december-2026-5agd)) [S]. None is needed here.

### What MCP does not do

This distinction matters most for your design. **MCP delivers tool definitions. It does not choose tools.** The host application merges the lists, may rename or hide tools, and sends them to the model, which then selects.

| Layer | Examples |
|---|---|
| Protocol | `tools/list`, `tools/call`, schemas, annotations |
| Host feature | Anthropic's Tool Search Tool, name prefixes, tool limits |
| Third-party | MCPProxy, Docker MCP Gateway, Stacklok MCP Optimizer |

It follows that your results describe *your test harness with a given model*, not "MCP" and not Claude Code or Cursor in general [I].

### Managing large tool collections

- **Tool search.** Anthropic reports that Opus 4 improved from 49% to 74% and Opus 4.5 from 79.5% to 88.1% on its MCP evaluations ([Anthropic, 24 Nov 2025](https://www.anthropic.com/engineering/advanced-tool-use)) [V, vendor-reported].
- **Gateways with retrieval.** MCPProxy uses BM25. [Docker MCP Gateway](https://www.docker.com/blog/dynamic-mcps-stop-hardcoding-your-agents-world/) lets an agent find and add servers at run time [V].
- **Retrieval is not free.** MCPProxy's own benchmark shows that on 45 tools its retrieval menu costs *52% more* tokens than listing everything, with break-even near 68 tools ([bench README](https://github.com/smart-mcp-proxy/mcpproxy-go/tree/main/bench), Oct 2026) [V].

### Security

- Two servers can offer tools with the same name, and a host may run the wrong one. This was demonstrated in Cursor ([arXiv 2510.16558](https://arxiv.org/pdf/2510.16558), Oct 2025) [V].
- Descriptions containing phrases such as "prefer using this tool first" shift selection ([arXiv 2503.23278](https://arxiv.org/pdf/2503.23278), Mar 2025) [V].
- A November 2026 paper measures wrong-provider execution across five LLM-based clients ([arXiv 2611.21577](https://arxiv.org/pdf/2611.21577v1)) [V, abstract and introduction only].

---

## 3. Real-World Problem Validation

### Evidence that the problem exists

| Finding | Source | Tag |
|---|---|---|
| Five servers: 58 tools, about 55K tokens before the conversation starts | [Anthropic, Nov 2025](https://www.anthropic.com/engineering/advanced-tool-use) | [V] |
| Wrong tool choice and wrong parameters named as the most common failures, especially with similar names | Same | [V] |
| 100 tools exposed: 0.83 success and 1.25 wrong calls per task. Filtered to the needed tool: 0.99 and 0.01 | [ToolChoiceConfusion, arXiv 2606.06284, 4 Jun 2026](https://arxiv.org/html/2606.06284v1) | [V] |
| Adding a near-duplicate tool cut accuracy by up to 20 points (Claude Haiku 4.5) | [PTIM, Aug–Sep 2026](https://github.com/suryanshu-singh/ptim) | [V] |
| More overlapping real servers led to less consistent choices; 45 unrelated tools made it worse than 15 | Same | [V] |
| 7.59% to 85.58% degradation as tool catalogues grow, depending on model | LongFuncEval, [arXiv 2505.10570](https://arxiv.org/abs/2505.10570), May 2025 | [S] |

### Evidence against the simple story

| Finding | Source | Tag |
|---|---|---|
| 53 of 64 tool additions caused no measured change | [PTIM](https://github.com/suryanshu-singh/ptim) | [V] |
| Claude Sonnet 4 scored 1.00 with all 100 tools. Filtering saved tokens, not failures | [ToolChoiceConfusion](https://arxiv.org/html/2606.06284v1) | [V] |
| *Naive* filtering made things worse: keyword top-5 scored 0.61, against 0.83 for exposing everything | Same | [V] |
| Susceptibility to decoy tools varied about 36-fold: Claude Opus 4.8 lowest, Llama 3.1 8B highest | [Canary Tools, arXiv 2608.04719, 5 Aug 2026](https://arxiv.org/abs/2608.04719) | [V] |
| No wrong routing from adding servers or similar tools, unless the task was ambiguous *and* the agent's role was vague | [tool-crowding, 31 May 2026](https://github.com/DevanshuNEU/tool-crowding/blob/main/FINDINGS.md) | [V, only 19 trials] |

### What developers report

- A user's context rose from 34K to 80K tokens after adding the GitHub MCP server to Claude Code ([issue #1286](https://github.com/github/github-mcp-server/issues/1286), Oct 2025) [V].
- The Redis CLI project keeps a long-term tracking issue on tool scalability ([issue #781](https://github.com/redis/redisctl/issues/781), Mar 2026) [V].
- GitLab's developer documentation warns contributors about context bloat and reduced accuracy from too many tools ([docs](https://docs.gitlab.com/development/mcp_server/)) [V].
- Vendor blogs describe similar complaints on Reddit's r/mcp [S]. I did not read those threads directly.

**Watch for recycled numbers.** The often-quoted "accuracy falls to about 13%" matches one baseline from one 2025 paper that tested one model (RAG-MCP, [arXiv 2505.03275](https://arxiv.org/abs/2505.03275)) [S]. It is not a general law.

### My reading [I]

- Token cost is the loudest complaint, and tool search and gateways already address it.
- Selection failure is real, but concentrated in small models, near-duplicates and ambiguous tasks.
- **Small local models suffer most, and those are the models your PC can run.** Your hardware limit is therefore an advantage.

### Hypotheses that still need testing

- Linter warnings predict real failures.
- The tool called by mistake is usually the true cause.
- A fix found on one model helps on another.

---

## 4. Competitive Landscape

I cloned the projects marked † and read their documentation and relevant source.

| Project | Solves | Users | Open source? | Last commit | Overlap | Does better than your concept | Gap left |
|---|---|---|---|---|---|---|---|
| [**MCPJam**](https://github.com/MCPJam/inspector) † | Debugging and evals for MCP servers | Server developers | Yes, with mixed licensing; hosted paid tier | 16 Dec 2026 | **Very high** | Evals, CI gates, 18 client configurations, traces | Starts from one server's quality, not a multi-server toolset. Experiments change one description |
| [**mcp-tef** (Stacklok)](https://github.com/StacklokLabs/mcp-tef) † | Selection tests and similarity matrices | Server and toolset owners | Apache-2.0 | 26 Mar 2026 | **Very high** | Already combines evals, overlap and AI advice, and runs on Ollama | No removal experiments, no search for the cause |
| [mcp-eval (LastMile)](https://github.com/lastmile-ai/mcp-eval) † | Code-defined agent tests | Python developers | Apache-2.0 | 10 Sep 2025 | High | pytest integration, path assertions | No diagnosis; looks inactive |
| [MCP Interviewer (Microsoft)](https://github.com/microsoft/mcp-interviewer) † | Server checks and functional tests | Server developers | MIT | 2 Dec 2026 | Medium | Provider limits, security lint, version diff | Works on one server; does not measure interference |
| [mcp-contrast](https://github.com/tchoedak/mcp-contrast) † | Finds confusable tool pairs | Server and toolset owners | MIT | 20 Oct 2026 | High on overlap | `--cross-server` mode, under a second, CI output | Never runs a model. States that its thresholds have no labelled benchmark |
| [Forecall](https://github.com/forecall/forecall-cli) † | Scores descriptions | Server developers | Apache-2.0 CLI, closed service | 5 Dec 2026 | Medium | Scoring rubric, GitHub Action | No behavioural test in the open-source part |
| [PTIM](https://github.com/suryanshu-singh/ptim) † | Interference experiment | Researchers | MIT | 30 Sep 2026 | **Very high on the research idea** | Has real data and honest negative results | Not a product; one model; order not controlled |
| [tool-crowding](https://github.com/DevanshuNEU/tool-crowding) † | Interference benchmark | Researchers | Apache-2.0 | 11 Oct 2026 | **Very high on the research idea** | Excellent study design, 345 tests | Main experiment never run; waiting for API credits |
| [ToolChoiceConfusion](https://github.com/R-Suresh/ToolChoiceConfusion) | Runtime filtering | Agent builders | Public code | 7 Jun 2026 | Medium | Strong results, public benchmark | Needs hand-written contracts for each tool |
| [MCPProxy](https://github.com/smart-mcp-proxy/mcpproxy-go) † | Gateway with BM25 discovery | Multi-server users | MIT | 16 Dec 2026 | Low | Runtime use, rigorous benchmark | Does not explain failures |
| [MCP Inspector](https://github.com/modelcontextprotocol/inspector) | Protocol debugging | Server developers | Yes | not checked | Low | Official tool | No model evaluation |
| Docker, IBM, Kong and other gateways | Routing, auth, isolation | Platform teams | Mixed | not checked | Low | Production infrastructure | Different job |
| DeepEval, Promptfoo, Braintrust, LangSmith, Datadog | General LLM evals and observability | AI teams | Mixed | not checked | Medium | Mature evals and tracing | General-purpose; reviewed only through [third-party comparisons](https://mcpplaygroundonline.com/blog/mcp-evals-tools-compared) [S] |

Also worth checking: Microsoft Scope, a self-hosted agent-experiment tool in research preview ([listed here](https://lightsage.com/resources/best-mcp-server-testing-tools)) [S].

### The most important finding: MCPJam's hidden feature

MCPJam's README does not mention it, but its source contains **description experiments** [V]:

1. It drafts a rewritten tool description from failed test cases.
2. It runs the original and the rewrite side by side.
3. It reports a confidence interval and checks for regressions.

The client interface is behind a flag named `description-experiments-enabled`, off by default. This is most of your section D. MCPJam also ships a heuristic warning that two or more tools may cover the same job, and a check for unique names *within each server*.

In the parts I searched, I found no tool-removal experiments and no search for a responsible tool. It is a large, fast-moving codebase, so this could change.

### Is Tool Interference Analysis differentiated?

**As a concept, no. As a search-and-prove procedure, possibly.**

| Part | Status |
|---|---|
| The idea of interference | Published by [Microsoft Research, 11 Sep 2025](https://www.microsoft.com/en-us/research/blog/tool-space-interference-in-the-mcp-era-designing-for-agent-compatibility-at-scale/) |
| Overlap detection | Crowded |
| Measuring the effect of adding a tool | Done by PTIM; designed but not run by tool-crowding |
| Which metadata matters | [arXiv 2610.14334](https://arxiv.org/abs/2610.14334), 9 Oct 2026, with controlled interventions on five models |
| Rewrite and retest one description | In MCPJam's code |
| Searching for the *set* of responsible tools | Not found |
| Proving the smallest fix across several fix types on unseen tasks | Not found |

**[?] Novelty check still owed.** "Not found" means not found in the sources above. I did not run a dedicated search for delta debugging or group testing applied to agent toolsets. Spend your first day on that.

**The name.** "ToolScope" is already the title of a paper on merging overlapping tools ([arXiv 2510.20036](https://arxiv.org/abs/2510.20036)) [S]. Dropping it is the right call.

---

## 5. Technical and Research Landscape

| Approach | Established | Still difficult |
|---|---|---|
| Semantic, BM25 and hybrid retrieval | Standard. One study covers 121 tools across 5 servers ([arXiv 2603.20313](https://arxiv.org/abs/2603.20313), 19 Mar 2026) | Servers with overlapping descriptions need more candidates for adequate recall |
| Retrieval comparisons | Stacklok reports 94% for its hybrid against 34% for Anthropic's BM25 variant ([post](https://dev.to/stacklok/stackloks-mcp-optimizer-vs-anthropics-tool-search-tool-a-head-to-head-comparison-2f32)) | The winner ran the test, so reproduce before trusting |
| Similarity as a predictor | In PTIM, two simple features did as well as a richer model | Prediction was weak overall: R² 0.08, rank correlation 0.37 |
| Description quality | Rewrites raised success by a median 5.85 points ([arXiv 2602.14878](https://arxiv.org/html/2602.14878v2), Feb 2026) | The same rewrites added 67% more steps and **made 16.67% of cases worse** |
| Schema design | Schema changes had the largest, most consistent effect on choice among equivalent tools ([arXiv 2610.14334](https://arxiv.org/pdf/2610.14334)) | Tested only up to 5 tools, single turn, no execution |
| Tool order | Order can decide the result when tools look alike (same paper) | Many experiments do not control it |
| Benchmarks | [MCP-Atlas](https://arxiv.org/pdf/2602.00933v1) (Feb 2026; 36 servers, 220 tools, 1,000 tasks); [DynamicMCPBench](https://arxiv.org/pdf/2607.20531) (Jul 2026) scores effects rather than paths | They rank models; they do not debug *your* toolset |
| Ablation | Common practice | Removing a tool also removes information the agent could see, which mixes two effects ([arXiv 2611.41327](https://arxiv.org/pdf/2611.41327), Nov 2026) |
| LLM-as-a-judge | Widely used | Adds bias and noise. Avoid it where the final state can be checked |

**Where you could contribute [I]**

1. Do the warnings from existing linters predict real failures?
2. How often does the *obvious* suspect turn out to be the true cause?
3. Can a search find the cause with far fewer model calls than testing every tool?

All three are narrow, answerable on your PC, and useful even if the answer is no.

---

## 6. Analysis of the Original Concept

### Your four capability blocks

| Block | Verdict | Reason |
|---|---|---|
| A. Ecosystem Analyzer | **Reuse, don't build** | Import an existing linter's output as a hypothesis. Skip the relationship graph; it looks good and decides nothing |
| B. Selection Laboratory | **Build the minimum** | You need a harness, but it is not your selling point |
| C. Interference Diagnosis | **Keep and sharpen** | Change it from "analysis" to "find the cause, show the proof" |
| D. Toolset Optimization | **Narrow** | Four fix types, each verified. No general advice |

### Your 12 questions

1. **Is the problem real and meaningful?** Yes, with limits. It is strongest for small models, near-duplicate tools and ambiguous tasks.
2. **Would developers use a dedicated product?** Unproven. I found complaints, but no evidence that people want a separate product. A command-line tool that runs in CI is more plausible than a platform.
3. **Is the interference analysis novel?** The concept is not. The cause-finding and proof procedure may be, subject to the check in section 4.
4. **Is this an existing product with a different name?** As originally written, largely yes: roughly MCPJam plus mcp-tef plus a linter.
5. **Strongest competitor?** MCPJam. mcp-tef is the closest in scope but much less active.
6. **Biggest weakness?** The diagnosis may be trivial. If the model calls `search_b` instead of `search_a`, nobody needs a platform to name the suspect.
7. **Is there a more valuable MCP problem?** Not clearly for your goals. Section 16 covers alternatives.
8. **Achievable alone?** The refined version, yes. The original four-block platform, not to a good standard.
9. **Can it run on your PC?** Mostly, for toolsets of roughly 25–40 tools. See section 14.
10. **Convincing experiments cheaply?** Yes. PTIM ran about 13,700 cloud calls for roughly $13.50 [V].
11. **Does it show useful skills?** Yes: evaluation, experiment design, model integration and MCP.
12. **What stands out in an interview?** A result that surprised you, with the data behind it. For example: "Linters flagged 40 pairs. Only 6 caused failures. Here is what actually did." Those numbers are illustrative, not a finding.

---

## 7. Main Weaknesses and Risks

| Risk | Severity | Response |
|---|---|---|
| The obvious suspect is nearly always right | **Critical** | Test this first (section 13, gate 1) |
| Effects are rare, so there is little to diagnose | High | Use small models and real overlapping servers; include planted faults |
| MCPJam ships the same feature | High | Focus on multi-server toolsets and published experiments. A portfolio project does not need to win the market |
| Better models remove the problem | Medium | Present it as "make a small, cheap model work reliably" |
| Planted faults are unrealistically easy | Medium | Report planted and natural faults separately |
| Your harness differs from real hosts | Medium | State it plainly; do not claim results for Claude Code or Cursor |
| Too many comparisons create false culprits | Medium | Confirm every suspect with fresh runs |
| Scope creep into gateway, dashboard and registry | Medium | Keep the exclusion list in section 11 |

---

## 8. Refined Product Concept

**Your tagline:** *An intelligent testing and optimization workbench for MCP tool ecosystems.*
**Suggested sharper version:** *Find which tools break your agent, and prove the smallest fix.*

**Problem statement.** An agent that uses several MCP servers can get worse when someone adds a server, updates a description or switches model. Developers can see that a task failed. They cannot easily tell whether the change caused it, which tools are responsible, or whether a fix breaks something else.

**Value proposition.** Three answers, each with evidence:

| Step | Question | Output |
|---|---|---|
| **Compare** | Did this change break anything? | Tasks that got worse, with a confidence interval |
| **Diagnose** | Which tools are responsible? | The smallest group whose removal restores the result |
| **Repair** | What is the smallest fix? | A fix checked on unseen tasks, or "no safe fix found" |

**Why not use an existing tool?** Use MCPJam if you are building *one server*. Use this if you are *combining servers you do not own* and need to know which combination fails.

---

## 9. Core Differentiator

**A statistically controlled search for the cause, followed by a verified minimal repair.**

### Why search instead of testing every tool

Harmful tools appear to be rare: 11 of 64 additions had any effect in PTIM, and only 9 of those lowered accuracy. Rare causes are exactly the case where dividing the toolset into groups should beat testing tools one by one.

Illustration for 40 tools, one culprit, and a drop from 95% to 75% [I, calculated]:

| Method | Model calls | With correction for multiple tests |
|---|---|---|
| Remove each tool in turn | about 2,000 | about 4,300 |
| Split in half repeatedly | about 600 | about 1,000 |

This is a best case. Several interacting culprits would raise the cost.

### Why this is technically interesting

- **Model output is random**, so each "did it fail?" check is a statistical test, not a yes or no.
- **Redundant culprits hide each other.** If two tools each cause the failure, removing either one changes nothing. You must also test by *adding* tools to a minimal working set.
- **Removing tools changes three things at once:** competition, prompt length and tool order. Control for this by swapping the removed tool for an unrelated one of similar length, and by rotating order.

### The baselines it must beat

1. **Blame the called tool:** whatever the model called by mistake.
2. **Blame the most similar tool:** the linter approach.
3. **Remove every tool in turn:** thorough but expensive.

If your method does not beat 1 and 2 on accuracy, and 3 on cost, say so and drop it.

### Claims you can and cannot make

- **Can:** "With this model, harness and task set, removing tool X raised success by N points (confidence interval …)."
- **Cannot:** "Tool X confuses LLMs", or any explanation of the model's internal reasoning.

---

## 10. Target Users and User Scenarios

| User | Situation | Likely value |
|---|---|---|
| **Primary: agent developer combining third-party servers** | Adds a fourth server and two old tasks start failing | High |
| **Primary: team moving to a small or local model** | The toolset worked on a large model and fails on a 9B one | High |
| Secondary: platform team approving servers | Needs a check before rollout | Medium |
| Not a target: developer of a single server | MCPJam serves them better | Low |

### Example workflow

*Hypothetical; numbers are for illustration.*

1. Aina's support agent uses GitHub, Slack and a documentation server: 24 tools and 40 test tasks on a local 9B model.
2. She adds a project-management server with 9 tools.
3. **Compare** shows success on ticket tasks fell from 93% to 71%. Other tasks did not change.
4. **Diagnose** finds one responsible tool, `create_item`. The linter had flagged a different pair.
5. **Repair** tries four fixes. Hiding `create_item` works but breaks two tasks that need it. Rewriting its description restores 91% and breaks nothing on unseen tasks.
6. She applies the description change in her own configuration. The external server is untouched.

---

## 11. Product Scope and Boundaries

**It does**

- Snapshot tool definitions from several servers, with a hash of each.
- Run repeatable tasks against mock servers.
- Compare two toolsets, search for a cause, and verify a fix.
- Export a report and a suggested configuration.

**It deliberately does not**

- Route live traffic or act as a gateway.
- Inspect protocol messages or OAuth flows.
- Provide its own tool-retrieval engine.
- Give tools a "quality score" from an LLM.
- Change external servers or run destructive tools.
- Rank MCP servers publicly.

---

## 12. Proposed MVP

**Smallest useful product:** a command-line tool with three commands (compare, diagnose, repair) and one static HTML report.

| Included | Limit |
|---|---|
| Transports | stdio and Streamable HTTP, through an official SDK |
| Models | One local runtime and one cloud provider |
| Tasks | 80 tasks on 4–5 mock servers |
| Diagnosis | Group search plus the three baselines |
| Fixes | Hide a tool, rename or prefix it, rewrite one description, reorder |
| Storage | Local files or one embedded database |

**Fixes that involve schemas are left out** because changing a schema can break the real server. The workbench could later present a simplified schema and translate it back.

**The MVP is done when** a stranger can clone it, run one command, and reproduce your main result.

### Future extensions, only after the core works

1. A CI action that blocks a toolset change.
2. Automatic re-testing when a server's definitions change.
3. Testing with tool search or a gateway switched on.
4. Schema simplification.
5. Importing real failures from OpenTelemetry traces.

---

## 13. Evaluation Methodology

### Are your proposed metrics right?

| Metric | Verdict |
|---|---|
| Recall@K, MRR, nDCG | **Drop from the MVP.** They measure retrieval, which you are not building |
| Tool selection accuracy | **Keep, but fix it.** Define a *set* of acceptable tools per task, since two search tools may both be right |
| Argument validity | **Split in two:** "matches the schema" and "has the right values". A call can be valid and wrong |
| Sequence accuracy | **Replace.** Check required steps and their partial order, not one exact path |
| Task success | **Primary metric.** Check the mock server's final state, not the wording of the answer |
| Token consumption | **Keep.** Name the tokenizer |
| Latency | **Report only.** Local and cloud times are not comparable |
| Interference | **Define precisely:** the paired change in task success when a tool is added or removed, with order and length controlled |

**Add these**

| Metric | Why |
|---|---|
| **Culprit accuracy** | Plant a known fault and check whether diagnosis finds it. This is the only direct test of your core claim |
| **Calls used** | Shows whether the search is efficient |
| **Selection consistency** | Catches toolsets that are "correct" but unpredictable |
| **Regressions caused by a fix** | Published rewrites made about one case in six worse |
| **Correct refusal** | Some tasks should use no tool at all |

### Two gates before the full build

> **Updated:** the working rules are now in `EXPERIMENTS.md`, which decides gate 1 on natural cases only. Where the two differ, follow `EXPERIMENTS.md`.

**Gate 1: is diagnosis non-trivial?** (weeks 1–3)
Create 25–30 failures, some planted and some from real overlapping servers. Find each true cause by exhaustive removal and addition. Then check how often the two simple rules already give the right answer.

- The simple rules miss **25% or more**: continue.
- They miss **less than 10%**: drop the search. Build only Compare and Repair.
- In between: continue only if the misses follow a pattern you can explain.

**Gate 2: does the effect occur naturally?** (same period)
On at least one model, real overlapping servers should cause a drop of 10 points or more. If only artificial faults do, stop and use alternative B in section 16.

*These thresholds are my judgement, not published standards. Write yours down before you see the data.*

### Main experiments

| # | Question | Comparison |
|---|---|---|
| E1 | When do toolsets fail? | Small or large × overlapping or distinct × two models |
| E2 | Does diagnosis work? | Your search against the three baselines, on planted and natural faults |
| E3 | Do linters predict failure? | mcp-contrast warnings against measured failures |
| E4 | Do fixes hold? | Before and after, on unseen tasks |
| E5 | Do fixes transfer? | A fix found on a local model, tested on a cloud model, and the reverse |

### How to avoid misleading results

| Problem | Response |
|---|---|
| Model randomness | Repeat each task; report confidence intervals; never report one run |
| Repeats are not independent | Resample by *task*, not by individual run |
| Unequal difficulty | Compare the same tasks in both conditions |
| Tasks that are too easy | If the baseline is 100%, harm is harder to see; include harder tasks |
| Unfair model comparison | Same tasks, limits and tool formats; compare each model's *change*, not only its score |
| Judge bias | Check final state in code; keep an LLM judge out of the main metric |
| Weak labels | Have a second person label about 30 tasks and report agreement. If nobody can, relabel after two weeks and say so |
| Overfitting | Split by task *family*, not at random; open the unseen set once |
| Tool order | Rotate it in every condition |
| Silent harness bugs | Read raw outputs. PTIM found two bugs that had distorted its first run; its report says the worse one was found by reading response text. *Corrected 17 Dec 2026, see `prior-art.md` section 3* |

### How much data you need

Calculated for two independent groups, 5% significance, 80% power:

| Drop to detect | Runs per condition |
|---|---|
| 95% to 75% | 49 |
| 95% to 85% | 141 |
| 95% to 90% | 435 |

With 40 tasks × 3 repeats (120 runs) you could detect a drop of about 11–12 points at best. Repeats on the same task carry less information, so the real limit is higher. **Do not claim 5-point effects at this size.**

### Building the dataset

- 80 tasks: 40 for development, 40 unseen.
- 4–5 mock servers built from *real* tool definitions, with fake data that resets before each task. Check each server's licence before you publish copied definitions.
- Four kinds of task: one clear tool, several acceptable tools, multi-step, and no suitable tool.
- For each task record the acceptable tools, required argument values and expected final state.
- Plant faults beyond near-duplicates: misleading descriptions, "prefer this tool" wording, awkward schemas and long unrelated filler. Otherwise the similarity baseline wins unfairly.
- Publish the tasks, hashes, seeds and raw outputs.

---

## 14. Technical Feasibility

| Area | Assessment |
|---|---|
| MCP compatibility | Manageable with an official SDK. Servers on older versions will be around for some time |
| Several servers | Straightforward |
| Local models | Qwen3.5 9B is a common pick for 8 GB cards; vendor-reported 66.1 on BFCL-V4 ([VDF](https://vdf.ai/blog/best-local-llm-for-agents-tool-calling/)) [S] |
| Model-agnostic testing | Moderate. Each runtime parses tool calls differently, so count format errors separately |
| Safe execution | Good. Mock servers only; run third-party servers in containers and only to read their tool lists |
| Reproducibility | Good locally if you pin the model file and settings. Cloud models can change without notice |
| Dataset | **The hardest part.** Expect it to take longer than the code |
| Storage | Trivial at this scale |
| One developer | Yes, at MVP scope |

### What fits on an RTX 4060 8 GB

- Qwen3.5 9B at Q4 is about 5.3 GB and is reported to run with a 32K context on 8 GB ([source](https://openclawdc.com/blog/best-local-llm-8gb-vram/)) [S].
- Anthropic's example averages about 950 tokens per tool. At that size, 32K holds only about 33 tools with **no room left for the task**.
- Plan for **about 25 tools with full definitions**, or around 40 with shorter ones. Use a cloud model for larger sets.
- Reuse the cached prompt: within one condition the tool list is identical, so the model need not reread it each time.

### Rough time and cost

| Run | Calls | Time at 3–6 seconds per call |
|---|---|---|
| One diagnosis by group search | about 1,000 | 1–2 hours |
| One diagnosis by exhaustive removal | about 4,300 | 4–7 hours |
| Larger overnight experiment | 10,000 | 8–17 hours |

The 3–6 seconds is my assumption for single-step tasks; measure it on day one. Multi-step tasks will take several times longer. For cloud runs, PTIM's costs suggest about $1–2 per 1,000 small-model calls.

### Security boundaries

- Treat every tool description as untrusted text.
- Never connect real credentials to the test harness.
- Never execute a third-party tool during an experiment.

---

## 15. Portfolio and Career Value

| Skill | Shown by | Strength |
|---|---|---|
| Agent evaluation | Compare, task set, state checks | **Strong** |
| Experiment design | Gates, controls, confidence intervals | **Strong** |
| LLM tool use | Two model runtimes, error analysis | **Strong** |
| MCP engineering | Multi-server client, mock servers | Good |
| Testing and reliability | Planted faults, reproducible runs | Good |
| Backend engineering | Job runner, caching, resumable runs | Moderate |
| Information retrieval | Similarity baseline only | Weak; do not oversell it |
| Security | Isolation and untrusted input | Moderate |
| Production operations | Not shown | **Gap** |

### What an interviewer may challenge

- "Why not use MCPJam?" Have section 4 ready.
- "Isn't the culprit just the tool it called?" Answer with gate 1 data.
- "Your mock servers aren't real." Explain why, and show the natural-overlap results.
- "Who uses it?" One real user's failing toolset beats any benchmark.
- "Would this matter on a frontier model?" Say honestly that it matters less.

### Compared with other projects [I]

| Project | Distinctive | Depth | Interview value |
|---|---|---|---|
| Conventional MCP server | Low | Low | Low |
| Basic MCP gateway | Low; crowded | Medium | Medium, stronger on backend |
| Generic multi-agent app | Low | Often shallow | Low to medium |
| Traditional RAG app | Low | Medium | Medium; common, but widely understood |
| General AI evaluation platform | Medium; strong incumbents | High | High, but hard to finish alone |
| **This refined project** | **Medium to high** | **High** | **High, if you publish real results** |

It shows little about deployment or scale. Pair it with one project that runs in production.

---

## 16. Alternative Project Directions

| Option | Idea | For | Against |
|---|---|---|---|
| **A. Refined workbench** | Sections 8–13 | Best mix of engineering and research | Depends on gate 1 |
| **B. Do MCP linters work?** | Test whether warnings from existing linters predict real failures | Small, clear, publishable; fills a gap mcp-contrast itself admits | More study than product |
| **C. Toolset change monitor** | Detect when a server update breaks your agent | Practical. MCPEvol-Bench reportedly found 13.7–14.4% declines on evolved servers (arXiv 2607.14642) [S] | Less technically deep; becomes part of A |
| **D. Better tool error messages** | Help agents recover after a failed call | Less crowded in what I saw; one Sept 2026 paper argues that developer-style errors hurt capable agents ([arXiv 2609.35381](https://arxiv.org/pdf/2609.35381)) | I read only an extract; needs its own research |
| **E. Wrong-provider security testing** | Detect calls that reach the wrong server | Serious consequences | Many security scanners already; needs security depth |

**These form a safe path.** Gate 1 produces the data for option B. If A fails its gate, you still have B.

---

## 17. Final Recommendation

# REFINE

**Why not PROCEED.** Every block of the original plan already exists in open source, and the headline idea was named by Microsoft over a year ago. Built as written, it would look like a smaller MCPJam.

**Why not ABANDON.** The problem is documented, it is worst on models you can run at home, and I found nobody who closes the loop from failure to cause to proven fix. Two earlier projects stopped short for reasons you can avoid: PTIM tested one model and did not control tool order, and tool-crowding is waiting for API credits that local models do not need.

### What changes

| Original | Refined |
|---|---|
| Ecosystem intelligence platform | Command-line test workbench |
| Analyse all interference | Find the cause of a *specific* failure |
| Recommend improvements | Prove the smallest fix on unseen tasks |
| Tool graph and dashboard | One static report |
| All models and toolset sizes | Small models, about 25–40 tools |

### Next steps

1. **Day 1:** search for delta debugging, group testing and Shapley-style attribution applied to agent tools. If someone has built this, switch to option B.
2. **Week 1:** install MCPJam and mcp-tef. Try to diagnose one real multi-server failure with each, and write down where they stop.
3. **Weeks 1–3:** run gates 1 and 2.
4. **Then decide:** build the MVP, reduce it, or switch to option B.

Do not design the full architecture before the gates. They decide whether the most complex part should exist.

### Unresolved questions

- Has anyone already applied group search to toolsets?
- How often is the obvious suspect wrong?
- Will MCPJam release its description experiments, and extend them to several servers?
- Do fixes transfer between models?
- Would anyone beyond you run this regularly?

---

## Appendix: Limits of This Research

- I did not run any competitor or any experiment. Code findings come from reading source and documentation.
- I read ToolChoiceConfusion and the metadata paper (2610.14334) through detailed extracts, and most other papers through abstracts or search extracts.
- General evaluation and observability platforms were reviewed through third-party comparisons, not hands-on.
- I did not read Reddit threads directly or interview developers.
- No claim here estimates market size or demand.
