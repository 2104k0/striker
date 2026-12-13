# Will the complete answer work as one plan?

Read the original request and its latest clarifications, then read the current public text. Look across sections and follow the order in which the user would make decisions and do the work. Earlier cards may each be right within their section while relying on incompatible assumptions.

For a repository plan, skip the general check and use **Implementation design** below. For other routes use only the general check. File mode: record the final finding as instructed in the journal format. Read-only mode: no journal.

## General check

1. Pick a consequential item used in more than one place. Trace it from its first use to the final decision. Compare version choices, deployment conditions, data and measurement roles, resource limits, acceptance criteria, or the evidence status of a result where they recur. Start with a claim changed during review or one that could invalidate the recommendation. For a short answer, compare its single claim and any qualification directly with the user's requirement.
2. Walk a concrete case through the relevant sections. When an earlier gate blocks the current request, assume that gate passes for the purpose of testing any later promise the answer still makes. Pick the consequential failure, changed assumption, or combination of conditions most likely to expose a disagreement between sections. Follow it to the resulting action and user-visible state. Check separate cases when they could change the decision independently.
3. Repair every affected passage together. Carry forward any binding qualifier or detail established by an earlier card. If an observation is unavailable, state what remains unknown and which branch of the recommendation depends on it. Re-evaluate the concrete case using the edited answer.
4. For full and decision reviews, compare the original requirements against the condition list and the final text. Add any missed consequential condition to this card's record and check it before delivering. Resolve every `recheck` against the current answer and artifact. A condition supported only under a discarded option needs fresh evidence or a public qualification. For a necessary condition that fails, make the stop or fallback decision explicit.
5. In a plan, run the case as the person carrying it out, with the stated inputs and access. Identify the trigger, action, applicable deadline, and visible result or persisted state. If any of these is needed to choose a branch and the plan leaves it implicit, make it explicit or qualify the decision. For a decision, follow a failed or inconclusive first check to the next feasible action. Compare the opening recommendation with that branch; remove unsupported certainty. For a compact answer, use the single requested result and its decisive check.
6. Inspect every new **stop or switch rule** in the final wording. Could a case miss this proposed cutoff but still pass the user’s actual test? If so, it is not a necessary condition. Separate optional margins from release criteria, and remove any unjustified veto from the schedule and fallback too. Recheck the requested length and format.

A CLI plan may promise that invalid input leaves the user's CSV unchanged while instructing the implementation to stream rows directly into that file. Walk a valid first row followed by an invalid row through the full plan. Correct the publication step and the acceptance example together. A benchmark presents a similar conflict if the same workload decides which configuration wins and is then presented as independent release evidence. Trace when the result becomes visible and which decision it can change.

### When the deliverable is a plan

Rebuild the public plan around the decisions the reader must make, not the order of the cards. Lead with what to do next, why it beats the strongest alternative and what to defer. Connect each consequential step to a prerequisite, observable result and next decision. Show how a failed **or inconclusive** check changes the remaining work while preserving a usable fallback. Distinguish user requirements, measured facts, derived bounds and proposed timeboxes. Cut new work that has no time slot or displaces a required check. Keep future extensions out of the critical path. Replace superseded advice instead of appending exceptions. Give each decision rule one authoritative formulation, especially in the timeline and fallback. Remove duplicate checklists; keep enough detail to begin without another design meeting.

## Implementation design — repository only

Write the actual engineering plan now, in the user's language. Unless they chose a format, use the six sections below. Start from the result of the implementation proof you just completed. Include that worked case and the mechanism that makes its prediction possible. Supply the facts and decisions in the answer, not a list of future questions or checks. Cover every independent requirement; one example cannot stand for a different contract.

### 1. Decision and scope

Recommend one design for the **complete requested capability**. Distinguish what works today, the first useful increment and the first increment that actually satisfies the request. Identify a concrete execution where the closest cheaper alternative fails, or keep it if sufficient. Do not redirect the project to a related defect or optional feature.

### 2. Existing path → replacement

Walk the same real operation before and after the change. Use a small table or precise prose: inspected file and symbol → current input and timing → changed owner and output → old behaviour removed or retained. Include the two decisive source checks. Protect unrelated modes by default. Label proposed interfaces and uncertain facts. Do not infer execution from a name, or absence from a search.

### 3. Implementable mechanism

This is the core of the answer. Give an interface and **ordered pseudocode or equations** for the hard operation. Account for each input, transformation and effect. Match the actual driver. Show what happens on both the first and the following update. Work through the applicable case, not just its happy path:

- **Quantitative or coupled work:** specify conventions, units, reference points, unknowns, rates and interactions. Match each independent unknown to a determining equation or rule. A formula for the total is insufficient if the components evolve. Show how interactions reach each participant, which state advances once and which version of every reused contribution enters the calculation. Keep reporting separate from the update. Address any old calculation that would now produce the wrong response, including auxiliary paths. Show an independent numerical check and the effect of refining the step.
- **Protocol:** required whenever participants can progress or fail independently, including a change of observer or process. Give both sides of the protocol. Define the object, the specific operation on it, the authority of each participant, version scope, visibility and completion. Name the exact action enforcing each ordering assumption. Specify what survives cancellation, expiry, loss of a participant or loss of permission. Trace the last retrievable result through cleanup. A local timeout or wait is not proof of what another participant did.
- **Other transformations:** specify state, order, invariant, boundary input and exact resulting output. Demonstrate the difference if a conversion, validation or ordering step is skipped.

### 4. Break the proposed design

Include **one worked failure trace** through the full capability. Show the starting values, the exact sequence and the externally visible outcome under both the tempting shortcut and the corrected design. This is a demonstration of the mechanism, not a list of risks.

- For a protocol, put the **last** change during a handoff, let an older action return late and assume no more traffic. Give a short timeline: action → state each side can observe → exact result. What makes the receiver ready? How are actions during the gap covered? What detects an omission, rejects an obsolete completion and prevents repeated effects? Show why the ordinary guard still applies on the exceptional path or how that path is protected. If necessary, choose a barrier or a recoverable record of changes. Reordering two calls or comparing counters is not proof by itself.
- For coupled updates, change a shared input between stages. Calculate the expected next state, not just a simple total. Show that every related term uses the same reference and version. If the last stage fails, restore or reject the **whole** inconsistent update. Give a second independent check on an asymmetric case where simplifying assumptions do not cancel out.
- Otherwise use the input or resource limit most likely to expose a wrong result and work through to the visible failure.

### 5. Falsifiable checks

Give implementation-ready fixtures: actual inputs and actions → independently derived expectation → observation point → defect detected. Check the underlying work as well as the visible result. Include the complete operation, a failure at the boundary, and a legacy control. For each distinct promise give its own observable pass condition. Use actual distinct participants for a cross-boundary test, controlled input, forced timing and a count at the source of the effect. Do not use a local simulation alone as evidence for a system-wide claim. Tie these to real test entry points or identify proposed scaffolding.

### 6. Delivery and failure limits

Map each increment to integration points, verification, a concrete decision on failure and a usable rollback. Account for mixed states, initialization and recovery where applicable. Bound the full workload including blocked and exceptional work. Give a realistic measurement and how it would change the design. Distinguish requirements from proposals and observed results from predictions.

Before sending, re-evaluate the example with the stated inputs and the exact operations above. Could the cheapest broken implementation still satisfy it? Check every independently requested capability against a specific mechanism and test, especially the last increment. Could the tests pass while a required effect is missing or duplicated? Resolve contradictions across sections. Omit the review process, conditions list, card names, status IDs, speculative extensions and repeated summaries. Deliver the plan itself.
