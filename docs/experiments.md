# Does Striker produce a more usable plan?

**Proposal, not benchmark results.** Keep the current skill unchanged until a test separates the value of its review from the value of spending more time. The unit to compare is a developer's plan for a specific commit, not a card, a paragraph or a reviewer vote.

**Before buying any model runs:** establish host compatibility. On Linux, the stock launcher's provider-free `--check-only` passes in a clean OpenCode 1.19.6 profile and fails on 2.6.7: `Unknown subcommand "skill" for "opencode debug"`. Keep that failure visible. If testing a new adapter, verify the skill is absent in the original session and present for the revision; inspect tool permissions and replay a fixture end to end before paying for a benchmark.

## 1. Compare two ways of reviewing the same draft

**Question.** If the same model gets the same complete plan and the same budget, do the cards find mistakes an ordinary second pass misses?

In earlier [HTTPX and ripgrep comparisons](../checks/draft-first/results.md), Striker's revisions beat ordinary second revisions on total score by 1.83 and 1.00 points. On the six criteria for the engineering mechanism, the differences were **0.00 and −0.17**. A higher total can mean a better rollout section without a better design.

Start with these three briefs. They give a developer's outcome and constraints, not a solution. Select compatible commits and verify the fixtures **before** generating any plans. The cases below illustrate the checks; keep the exact evaluator fixtures, event orders and expected results out of the model's checkout.

| Brief to the planner | What the evaluator should be able to distinguish |
| --- | --- |
| **Open WebUI:** resume an interrupted document import without duplicating already indexed entries. Preserve the existing import flow. | Stop after a record commits but before the progress update. Resume on the same input. Check record identities and counts, not just a “completed” message. |
| **JSBSim:** add control-input recording and replay for a civilian trainer without coupling replay to display rate. State exactly what “repeatable” means. | Keep dynamics step, aircraft, initial state and event script fixed. Change only the host's render schedule; compare the effective simulation tick of each input and the resulting state within a tolerance set from repeated baseline runs. Do not equate different dynamics step sizes. |
| **Game save system:** add autosave and keep old saves loadable. Closing the game during a save must not corrupt the player's last good save. | Open an actual old-format fixture, stop the write on either side of the commit boundary, then reopen through the game's normal load path. Accept the old or the new committed state at the prescribed boundary, never a mixture. |

1. **Freeze inputs.** Record the target commits, skill revision, model/provider, host, temperature, tools, per-arm time and token caps. Use two independently generated drafts for each brief: six paired comparisons, a feasibility pilot rather than a population estimate. Keep the two previously studied repos separate from a genuinely unseen game repo.
2. **Make the comparison fair.** First produce and save an ordinary full draft **D** with no skill. Fork the same pre-review context and exact bytes: **N** gets one explicit ordinary request to improve the plan against the code, without cards; **R** gets the stock 14-card review. Both may inspect the same repository and edit only their own copy. Match time/token caps and available tools, record actual use, randomize run order. If the host cannot clone a session, rebuild identical review contexts for *both* arms and label this a replay rather than matching one arm to a richer history. An independent plain answer **C** is useful context, not the control for this comparison. The existing `--compare` launcher alone does **not** create N.
3. **Judge the mechanism blind.** Strip arm names and shuffle the final files. Score each required behavior against the frozen code: exact owner/input, implementable transition, test that rejects a plausible wrong design. Count concrete contradictions and missing decisions; do not score length, links or steps read. Run the decisive check when possible. A required claim that cannot be checked stays *unverified*, not passed.
4. **Report every pair.** Show N and R beside their common D, hard constraints dropped or recovered, wall time, token breakdown (including cache), and strict CLI completion separately. Do not score absent files as zero or replace stopped runs with retries. Reviewer votes on one plan are not additional task repetitions.

**Decision:** advance only if R beats N on executable engineering checks on at least two of the three tasks, no non-negotiable contract is lost on the third, and both arms finish within the agreed limits. Report ties, regressions and missing pairs. This is a proposed pilot gate, not evidence of a universal gain. Before changing the default, repeat on fresh tasks in unrelated repositories.

## 2. Hand the plan to someone who did not write it

A plan can name the right modules and still leave a crucial decision to the implementer. Give each anonymized **N** and **R** to a fresh implementation session with the **same pinned code, original brief, executor model, permissions and budget**. Do not provide card history, the rival plan, solutions or hidden fixtures. Use independent clean checkouts and counterbalance the order.

Ask for just the first shippable slice that exercises the critical behavior. Run the previously frozen acceptance tests through the public entry point and the old path. Record which tests pass, how many times the implementer had to invent a missing rule, unintended code changes, and time to the first passing slice. Check a sample manually: a bad executor is not automatically a bad plan. If only rubric scores rise while builds still fail the same contracts, improve the handoff rather than adding more cards.

## 3. Is every card earning its place?

Only after the comparison above, try a short review against the stock route on copies of the same draft. For the short arm, try four checks: **decision and evidence → hardest state transition → test that rejects the wrong result → release and recovery**. Keep the ordinary-review arm for context and hold the *maximum* budget constant; unused budget is a result, not a requirement to fill.

For each revision, trace which hard failure was fixed and which previously correct requirement was lost. Record tool calls, time, cached/uncached input and output separately. Do not drop cards because they made few text edits: a check is useful if it prevents a material error. Prefer the shorter candidate only if it preserves the mandatory behavior and at least matches the stock route on the blind handoff at lower observed cost. Otherwise keep the current route.

[Benchmark figures and data](../checks/figures/README.md) · [Earlier same-draft variations, including losses](../checks/focus/README.md) · [Project home](../README.md)
