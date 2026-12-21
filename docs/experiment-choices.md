# Choices to settle before `EXPERIMENTS.md` is LOCKED

22 Dec 2026, by Claude, for the owner.

**Settled on 22 Dec 2026: the owner chose every suggestion (1A to 8A).** The text is now in `EXPERIMENTS.md`, which is the version that counts; there, the 23 tasks and "new failure" are defined more exactly. The rest of this file is kept as the reasoning behind it.

**How to answer:** "all as suggested", or for example "1A, 2A, 3B, ...". Choices 1-6 are needed before gate 2. Choice 7 decides how much work follows. Choice 8 matters only if gate 1 is run.

| # | Question | Suggestion |
|---|---|---|
| 1 | What exactly passes gate 2? | A: drop of at least 10 points, and the interval above zero |
| 2 | What if the result is neither a pass nor a clear fail? | A: add a third result, "unclear" |
| 3 | Two models: is one pass enough? | A: yes, with both always reported |
| 4 | What does the 60-95% base check cover? | A: all pairs together (you decided this; it needs the wording) |
| 5 | Which settings are fixed for gate 2? | A: those of the base runs, a new seed, tool order kept |
| 6 | Which extra numbers are reported? | A: three, named in advance, none of which decide |
| 7 | Gate 1 needs 15 natural failing cases; we can have at most 8 per model | A: keep the rule and accept that Diagnose will probably be dropped |
| 8 | Definitions for gate 1 | A: the three below |

## What gate 2 can detect

Simulated with the measured success rate of each of the 40 tasks (1,500 simulated gates per row, 5 repeats). "Pass" is choice 1A; "clear fail" means the whole interval is below 10 points.

| True situation | True drop | Pass | Clear fail | Unclear |
|---|---|---|---|---|
| No harm | 0 | 0% | 99% | 1% |
| 4 tasks lose half their successes | 4 | 1% | 46% | 53% |
| 8 tasks lose half | 9 | 37% | 3% | 61% |
| 6 tasks fail completely | 13 | 85% | 0% | 15% |
| 12 tasks lose half | 13 | 89% | 0% | 11% |
| 8 tasks fail completely | 17 | 99% | 0% | 1% |

- **Good at the extremes, weak in the middle.** No harm and drops of 13 points or more get a clear answer. Drops of about 4 to 10 points often do not.
- **More repeats barely help**: 10 instead of 5 gives almost the same table. Only more tasks would.
- **Only 23 of the 40 tasks can show much harm.** Eleven never succeed in the base condition, and six need no tool. A 10-point drop over 40 tasks therefore means about 17 points on those 23.

## 1. Gate 2 pass rule

"A drop of 10 points or more with a 95% interval that excludes zero" can be read two ways.

- **A (suggested).** The measured drop is at least 10, and the interval's lower end is above 0.
- **B.** The interval's lower end is at least 10. Much stricter: a true drop of 17 would pass about 3% of the time, and only a drop of about 26 passes reliably (88%).

> **Pass:** on at least one model, the measured drop is 10 points or more and the lower end of its 95% interval is above zero.

## 2. A third result

Now, everything that is not a pass is "Fail: stop". That treats "there is no harm" and "we cannot tell" alike, and the table shows that the second is common for middling drops.

- **A (suggested).** Clear fail and unclear are separated. Unclear leads to the second model, never to a changed rule or more repeats until it passes.
- **B.** Keep it as it is: simpler, but a real drop of 9 points would end the project as "no problem found".

> **Clear fail:** the upper end of the interval is below 10 points. Stop and switch to alternative B.
> **Unclear:** anything else. Run the second model. If neither model passes, gate 2 is **not passed**; report the drop and interval, and do not describe it as "no effect". Switch to alternative B.

## 3. Two models

Passing if either model passes raises the chance of a false pass.

- **A (suggested).** Accept it. In the simulation a false pass with no harm did not occur in 1,500 gates, because rule 1A also asks for 10 points.
- **B.** Use a 97.5% interval for each model.

> Gate 2 passes if either model passes. Both results are always reported, also when the first one passes.

`EXPERIMENTS.md` names a small cloud model as the second one. That needs a cost estimate and your approval when it comes up, not now.

## 4. Base check

You chose the total (`DECISIONS.md` row 30). It stands at 66.5%, with Slack/Teams alone at 55.4%.

> **Base check:** base success over all pairs together should be between 60% and 95%, measured in the gate run itself. Report each pair's rate next to it.

## 5. Settings for gate 2

- **A (suggested).** As below.
- **B.** The same with thinking on. `DECISIONS.md` row 17 leaves this open until now. Thinking may raise success, but it is slower, and the base rates would have to be measured again.

> **Settings:** `qwen3:8b` (digest `500a1f067a9f`), 24K context, temperature 0.7, thinking off, 8 steps, 1,024 reply tokens, 5 repeats, run seed 3. Both conditions are run fresh. The base tools keep the same relative order in both conditions, and the added tools are slotted in at seeded places.

The last sentence needed a small code change (made and tested 22 Dec 2026): before, adding the second app reshuffled the base tools as well, so order would have differed along with the toolset. Expected time: about 1.5 hours.

**To disclose in the change log.** The timing runs of 21 Dec 2026 showed both apps for the 14 GitHub/Jira tasks (`results/timing-*`, 28 trials each, mislabelled "base"). They were read for timing and mock bugs before this file was locked, so a little of the "added" condition has been seen. They are not used in the gate.

## 6. Extra numbers, named in advance

Choosing these after seeing the data would let us pick whichever looks best.

- **A (suggested).** Report the three below, and never use them for the decision.
- **B.** Report only the main drop.

> **Also reported, not used for the decision:** (a) the drop for each pair; (b) the drop on the 23 tasks that need a tool and succeeded at least once in the base runs of 22 Dec 2026; (c) the share of new failures in which a tool of the added app was called.

## 7. Gate 1: not enough cases

Gate 1 needs **15 natural failing cases**. A case is one task family with one group of added tools. We have 8 families and one added app for each, so **at most 8 cases per model**, and that only if every family fails. Two of the families have just 2 tasks, not 5. Even with two models the maximum is 16. Time is a problem too: 71-94 hours for the planned 15,000-20,000 trials, against the 13-33 assumed.

- **A (suggested).** Keep the rule as written. It already says what happens: fewer than 15 cases is recorded as a finding, gate 1 is not passed, and Diagnose is not built. The project then rests on Compare, Repair and the gate 2 result. Failing cases that do turn up are described one by one, without a miss rate.
- **B.** Build more cases first: 4 or 5 more pairs, or bases combined with apps from other pairs, plus tasks for each. Every task needs your check. This is weeks of work for a part that may still prove unnecessary.
- **C.** Lower the number, for example to 6. Not advised: 1 miss in 6 is 17% and 2 in 6 is 33%, so one case would decide the gate.

> If gate 2 produces fewer than 15 natural failing cases, gate 1 is not run as a decision and is treated as not passed. The failing cases are described individually.

## 8. Definitions for gate 1

- **A (suggested).** The three below.
- **B.** Leave them open until gate 1 is planned. Safe only if no failing case has been looked at by then.

> - **When the simple rule is right:** only if removing the one tool it blames recovers at least 80% of the drop. If the culprit is a group, blaming one member counts as a miss, because removing it would not fix the failure.
> - **Smallest group:** the fewest tools found by the search in step 2. If several groups of that size qualify, report them all.
> - **Most similar tool:** the highest TF-IDF cosine similarity between name plus description, with the word weights computed over all tools in the case.

## Not needed for the lock

`prior-art.md` suggests extra baselines for the later experiments E2 and E4 (a Shapley-style ranking, and keeping only the tools the base tasks need). They can be added when those experiments are planned.

## After you have chosen

1. You edit `EXPERIMENTS.md`, or tell Claude to paste in the text for your choices.
2. Claude makes the tool-order change, with tests, before the lock.
3. You set the status to LOCKED with a date, and it is committed.
4. Claude proposes the exact gate 2 commands. The run starts when you approve.
