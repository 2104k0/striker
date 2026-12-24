# Research roadmap — independent architectural consultation

Three independent Astra 6.2 MAX reviewers examined the current Striker cards and the completed stability/repair reports. The following are concrete hypotheses for project development, not implemented or validated release features. Keep U on main until a fresh, preregistered study supports a change. Do not iterate generic critique prompts merely because an aggregate score rose.

## 1. Test the necessity of each new predicate

**Candidate placement:** existing `03-invariant` / `05-contract`, no extra critic.

When a consequential new branch contains a composite condition such as `A && B`, test each added predicate in isolation: find reachable cases that keep the other relevant conditions unchanged and flip only that predicate. Ask whether the original contract actually requires a different outcome. Compare the useful correction without the predicate against the same correction with it. An unsupported restriction must not become an acceptance or refusal rule. If conditions cannot be varied independently, examine the interacting set and qualify uncertainty rather than inventing a case.

This targets the observed failure where justified owner-index recovery obscured a separate object-identity requirement. It is not merely a generic request for positive and negative examples. Risk: a fabricated "independent" condition can drop an essential coupled invariant; use actual reachable state and the original requirement.

## 2. Transfer a complete decisive transition rule to the implementer

**Candidate placement:** existing `05b-operation`, cross-check in `06-failure` and `08-oracle`.

For the consequential branched operation only, state a compact rule `state × input class → effect, next state`, including the remaining/default class and the priority of overlapping conditions. A downstream exception or correction changes the affected transition, not just a prose example. Derive acceptance outcomes from an independent oracle. Do not demand a table for a linear operation or falsely close an open-ended API's state space.

This specifically targets the observed case where the plan expressed a correct transition but the implementation inferred an incorrect next state. Risk: a wrong transition table may transfer a wrong mechanism more efficiently than ambiguous prose. It must be checked against the source, not treated as proof.

## 3. Check that the oracle accepts valid alternatives

**Candidate placement:** existing `08-oracle`.

On the same input and the same required observations, identify two independently justified implementations that differ only in an unspecified detail. Acceptance must admit both and reject a near variant that violates the actual promise. If the user requires particular identity, order, semantics or a resource limit, retain that invariant. If no second valid alternative is justified, do not manufacture one.

Existing checks emphasize rejecting erroneous implementations. This reverse check aims to detect overly restrictive acceptance tests and fabricated constraints. Risk: permitting a superficially valid alternative might weaken a genuine requirement; keep the original contract as the authority.

## 4. Optional Swarm: a witness, not a second critic

One author retains the current workflow. If a separate reviewer is authorized, give it only the task and source, not the draft, cards or author's findings. Its deliverable is a reproducible case, an independent expected observation and a plausible wrong mechanism that this observation distinguishes. The author validates the evidence and changes only the refuted step and acceptance criterion. No vote or obligation to invent a defect. Single-session fallback: fix the independent oracle from the requested contract or unchanged source before editing the mechanism, and qualify checks that cannot be executed.

Compare A (same author seeks a witness), B (fresh reviewer with access to the plan), and C (fresh reviewer blinded to the plan) after the same U draft and with matched work limits. Give the author the exact same frozen witness separately to see whether evidence, rather than a conference of agents, explains any gain. Keep ordinary U as the cheaper control. The optional mode is not automatically better, and a second model is not a requirement for using Striker.

## Evaluation and ship gate

First ablate hypotheses 1 and 2 independently (U, equal-budget extra self-review, U+1, U+2, and only then a combined candidate). Evaluate bidirectional-oracle and independent-witness changes separately. Freeze six diverse new public repository tasks, briefs, source pins, semantic obligations, hidden gates, legitimate alternatives and defective variants **before** plan generation. Include cases where identity or order is actually required and simple linear controls. Use the same frozen draft within a matched pair, independent repeated drafts across replications, anonymous plans judged by independent reviewers and passed to separate code implementers. Apply each plan's acceptance to the same legal and deliberately defective variants as well as running a frozen external gate on the actual resulting code.

Measure task-level success on all binding requirements, false refusals of valid operations, missed invalid operations, distinct regressions, and verified resource obligations; keep plan ratings separate. Compare total compute/tool work where reliable rather than counting cards. If tokens are unavailable, label matched budgets as matched limits, not equal realized cost. A positive aggregate cannot override a new material regression or a failed compatibility requirement. Use fresh Luna implementation trials and independent Astra evaluation, then a Sol XHigh holdout if the no-regression gate passes. No repository-specific conditions belong in the installed cards. A proposal only successful on the known TOMLKit or DSV case is not sufficient to release.
