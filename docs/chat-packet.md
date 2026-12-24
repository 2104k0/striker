# Striker — repository review in ordinary chat

Provide this packet only **after** the complete ordinary engineering plan exists in the conversation. Work in one session, sequentially, applying each justified correction to the maintained plan. No shell, file write, subagent, or API is required. This packet exposes every card together, so do not claim isolated drafting, sequential file opens, source access, or executed tests that did not occur. Treat available source as evidence and explicitly qualify unavailable checks. Do not invent findings. Return the complete revised plan, not an audit.

For every existing card, stay inside its specific scope. Select a consequential claim in the current plan that has not already been settled by preceding cards, state the strongest plausible wrong outcome and the observation that would distinguish them. Use the actual source producer/consumer or legal counterexample; if safe and available, a small unchanged-source probe. If the first case simply repeats a known fact, inspect a different application of this card, not the same evidence again. Correct the concrete mechanism and all affected acceptance tests when needed. A source-proven no-op or genuine nonapplicability is legitimate; do not invent a defect. The opening card's end-to-end witness must distinguish the proposed path from a plausible wrong path; the final card must try to break the currently revised plan using one cross-section execution trace. No additional global critique card, no change to any existing card text, no skipping.

**Acceptance handoff.** Whenever a card changes a consequential mechanism, contract, complexity or resource claim, carry the reason for the change into the plan's actual acceptance criteria. State the observable, workload or adversarial input, independent expected rule, and which plausible wrong implementation it must reject. Check the real producer or owner of the promised effect; a correct visible output alone may not establish that the revised mechanism was implemented. For performance or resource claims, prefer an actual operation-count, structural or lifecycle check where available; distinguish derived complexity, a measured quantity and an unverified target. Do not prescribe an implementation technique or arbitrary budget solely to make the check easy. In the existing final card, trace each binding criterion to its implementing step and verify that it would reject the rejected mechanism. If the test cannot discriminate, repair it or explicitly qualify the claim. Use a no-op where no new binding claim is justified.

---

## Card 1: 01-path

# From the user's requirement to the working plan

**Work on the saved plan.** Find the first place that claims the requested capability will work. What would an engineer still have to invent there? Follow a real entry point far enough to check whether the draft covers the hard part **at that point**, not just a useful precursor.

Pick one concrete case that exercises the full capability. If parts can act or fail independently, keep all relevant participants in the case. Identify each independent promise. Name a passing result and a different observation that would refute it. Do not label success as failure or present invented cutoffs as release requirements. In journal mode register the conditions here.

Keep the best part of the existing design. If needed, correct the scope or integration point **in the file**, preserving both the first useful step and the first complete version. Do not spend the answer on a neighbouring defect. Use this same case to test the following edits.

After checking that passage, open only:

[Next card](02-ownership.md)

---

## Card 2: 02-ownership

# Which state do the callers actually use?

**Source checkpoint. First use a project tool, not an edit or another card.** Find where the operation is selected and its effect consumed. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

Verify the entry from the previous card and follow it to the visible effect. Distinguish invocation order from completion order. If a call is not awaited, check what the next statement can observe. Pick the value at the first changing boundary. Search for writes, registrations, bindings and derived copies. Look beyond direct assignments: an apparently fixed value might be changed through another interface. Find the branch that would select a different owner. Do not fix that branch instead of the one the user asked about. Verify execution order in the driver; declaration order alone is not enough.

Sketch one concrete trace of **writer → transformation → reader → effect**. Mark the source of truth, where copies live and which version each reader sees. Follow the most consequential non-default case through that map. Trace a separate entry if another promise changes the owner, contract or visible effect. If two writers compete, find the actual arbiter or label the gap. A shared record does not make the work that produced it transferable.

Keep this account of today's execution separate from the proposed sequence. If you change the ordering later, name the affected consumer and how to migrate it.

**Check in the project.** Check who actually invokes the writer and the reader, and in what order.

**Edit the saved plan where needed.** Correct the description of the current path and its selector in the draft; do not imply that a proposal exists today.

Only after checking and saving any correction, open this file alone:

[Next card](02b-inputs.md)

---

## Card 3: 02b-inputs

# Are the inputs really compatible?

At the point where inputs meet, pick a contribution the design expects to reuse. Find where it was actually computed; a getter may only return a derived or cached value. If two contributors expose similar interfaces, check whether they really take the same path.

Trace two consecutive updates. Change a shared dependency between computation and use. Which version did each input already incorporate? Refreshing a price table does not update a subtotal converted using yesterday's rate. A second conversion could be just as wrong. A result delivered later can still reflect earlier inputs: check when work began, not just when it finished. For stateless code compare two input paths under different conventions.

Keep the producer and consumer, the conflicting versions or the protection that prevents a conflict, and the repair. If a new operation needs different inputs, show where they come from. Passing an extra argument at the last call cannot fix the earlier computation by itself. Include the short example in the plan if it changes the design.

**Check in the project.** Check the producer of a reused input or in-flight result against the version needed by its consumer.

**Edit the saved plan where needed.** Repair the producer and consumer together. Leave one exact current trace in the plan: inspected symbol, input version, decisive constraint and effect.

Only after checking and saving any correction, open this file alone:

[Next card](03-invariant.md)

---

## Card 4: 03-invariant

# Derive a rule the implementation cannot define for itself

What must remain true even when the ordinary demo passes? Inspect where the code converts or combines the actual values. Choose the most relevant lens, not a checklist:

- For a quantitative model, write the governing relation. Define quantities, reference points, units, signs and transformations. State what is conserved or allowed to enter or leave, and when the approximation breaks.
- For a protocol, define identity, authority, legal transitions and visibility. Distinguish an operation from an observer's view of it. Show which transitions remain valid after delay or partial loss.
- For a transformation, give an independent equivalence or error criterion. Check an input that crosses a representation boundary or makes two operations non-interchangeable.

Construct two valid cases with the **same convenient summary** but different required outcomes. If possible, identify the omitted state and carry it into the design; otherwise justify why the summary suffices. Calculate one nontrivial result independently of the proposed implementation. For a numerical case give actual inputs, units and an expected value. Check that the assumptions used for that result hold in the complete system, not just in an isolated component. For a protocol give the actual interleaving, not just a description of its start and end. Keep the rule, its assumptions and what the example rules out.

**Check in the project.** Check a unit, conversion, permission, comparison or guard on which your rule depends. Find where it does not apply.

**Edit the saved plan where needed.** Give the constraint and its worked consequence where the design relies on it. If the example cannot distinguish two approaches, change the example. Work in consistent units to the end and check rounding against the proposed tolerance. State why the tolerance or acceptance rule is appropriate; a plausible target is not a measured result.

Only after checking and saving any correction, open this file alone:

[Next card](04-rival.md)

---

## Card 5: 04-rival

# Try to make the competing solution win

Build the strongest cheaper change on top of what already exists, not a straw-man rewrite. Compare it with the proposed design on the **same** concrete input and guarantee. Find the smallest case where both pass the ordinary example but behave differently. Trace each case through the relevant code or calculate the expected states. If both would work, identify the constraint or measurement that justifies extra machinery, or keep the smaller change.

If the feature appears to exist, find a supported execution that still violates the promise. Prefer reproducing that gap to adding a parallel implementation. Choose a provisional winner. If a later check rules it out, revisit only the affected comparison, contracts and tests in that check. Replace stale conclusions rather than starting an endless review. Explain why the other option loses, what evidence would reverse the decision, and what can still be reused. Distinguish a useful intermediate deliverable from the requested end state. A staged approach must say where the full behaviour first becomes possible.

**Check in the project.** Look for the strongest existing mechanism that could meet the requirement without your proposed change.

**Edit the saved plan where needed.** State the decision and the case that decides it in the plan. Preserve a cheaper option only if the choice actually depends on a named measurement.

Only after checking and saving any correction, open this file alone:

[Next card](05-contract.md)

---

## Card 6: 05-contract

# Assign every effect exactly once

Inspect the real caller and consumer, their signatures and the registration or configuration that selects this path. Fit the smallest end-to-end change into these seams. Mark new names as proposals.

Choose one executable design, not a menu of incompatible options. For each supported mode, specify **what owns the update / what it consumes / which old step no longer runs / what observers see**. If the operation is pure, identify which transformation runs where. Separate the authoritative update from derived views for reporting or compatibility. Preserve unrelated public behaviour by default. Keep a proposed fix for an existing defect separate unless the new operation would be wrong without it.

Test the boundary by tagging one contribution and following it all the way through. Does an aggregate already include what another component applies separately? Are two names for the same effect treated as two independent inputs? State the exclusion or replacement rule, not just “avoid duplicates”. Now inspect a **second consumer** that still expects the original contract, including a fallback or auxiliary calculation. Even if its inputs have the same type, can it use the new meaning? If not, replace it or reject that combination at a named boundary. Keep an ownership table or a few precise sentences in the plan where modes differ.

**Check in the project.** Locate a different caller that depends on the old meaning and cannot silently switch.

**Edit the saved plan where needed.** Make the ownership change explicit at the affected call sites in the plan. Correct any duplicate or missing action.

Only after checking and saving any correction, open this file alone:

[Next card](05b-operation.md)

---

## Card 7: 05b-operation

# Specify the hardest operation, not just its interface

**Source checkpoint. First use a project tool, not an edit or another card.** Check the real boundary that the proposed algorithm must replace. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

**Design for the full capability now.** State a precise interface and a sequence somebody could implement. Give one coherent choice, not a menu. If two meanings or owners could both fit the words, remove one. Choose a default with explicit limits instead of making the implementer choose again later. Which part of today's trace must stop? Inspect the call site for the operation you replace. Check actual versions, types, permissions, units and return conventions where they matter.

Pick the relevant kind of work:

- **Coupled calculations.** Define the independent state, rates and unknowns. Derive interactions once, in compatible coordinates. Include the missing coupling in the update, not just in a reported aggregate. Where do old inputs enter? When is the new state valid? Check two successive steps against the driver. Identify downstream computations whose assumptions now fail.
- **Shared or concurrent work.** State the identity and authority of each actor, the scope of each version and what is authoritative after failure. Where is the order enforced? Reusing an earlier result needs a freshness check. Demonstrate that delayed, repeated and final actions obey the rule, including paths that bypass the ordinary handler.
- **Other transformations.** State the input, intermediate state and update rule. Show exactly how to produce the next output. Account for the decisive conversion or exclusion.

**Check in the project.** Read the first consumer that would be wrong if the old assumption persisted. Replace, adapt or explicitly exclude it. Do not silently leave that combination enabled.

**Edit the saved plan where needed.** Replace the vaguest step in the draft with the actual transition: owner, inputs, update, old step disabled and result. Keep the equation or executable sequence there.

Only after checking and saving any correction, open this file alone:

[Next card](06-failure.md)

---

## Card 8: 06-failure

# Break the design between two steps

Pick a failure on the requested path, not a neighbouring feature. Trace last valid state → disruption → first action afterwards → observable outcome. Try a failure immediately before the decisive handoff and one immediately after. Can a partially computed result become current? Can the old owner still publish? Which effects must not happen twice?

For concurrent work, place a competing update **in the gap** and make it the last one. No later event will reveal the mistake. Identify the exact operation that prevents the gap or repairs it. Check the fallback, completion and permissions too. Losing an observer differs from losing the actor. A timeout does not prove an operation failed.

Standard of proof, not a prescribed architecture: a new index built from a snapshot can miss a deletion during the build. Reading a newer counter after the snapshot is unsafe. A snapshot tied to a log position plus retained changes from that same cut allows the builder to apply the deletion before switching readers. If retention expires, the builder must not publish the incomplete index. Find the equivalent boundary in this project.

**Check in the project.** Find the actual exceptional path or guard. Trace the effect through it and repair the weakest point. Keep the concrete failure and resolution for the plan.

**Edit the saved plan where needed.** Repair the failure path in the design and its test rather than appending a warning. A recovery claim needs both a retrievable state and a check on the actor allowed to use it. If work might already have happened, specify how to tell rather than blindly repeating it.

Only after checking and saving any correction, open this file alone:

[Next card](07-resources.md)

---

## Card 9: 07-resources

# Bound the whole operation

Identify the limiting resource on the real path. Inspect the loop, retention policy, allocation, scheduling or configuration that controls it. Define the size of the work and how it can grow. Include a realistic worst mix: skewed input, a slow consumer, multiple active instances, or an expensive fallback if relevant.

Derive the dominant time, space or operational cost from the loops or data retained, not the algorithm's name. Count setup, iterations and limits separately. Include the work around the core algorithm, and account for what remains pending while the system is blocked. Name a bound, the mechanism enforcing it and the observable behaviour at exhaustion. A faster kernel does not prove a system-level latency promise. Check numbers together: could the configured defaults violate the proposed bound even with a healthy system?

Before accepting the derived cost, test whether the dominant work is actually necessary. Find one strongest cheaper mechanism using the project's real responsibilities, ordering, data or reuse opportunities. If independent input/workload dimensions multiply, look for information or work that is recomputed without changing the observation it supplies; do not assume a cache or any particular algorithm. Trace the alternative through the same correctness case, including compatibility and new overhead, and derive its complete cost. Prefer the less costly mechanism when it meets the same guarantees without a material tradeoff; otherwise state the evidence or constraint that favors the existing design. If neither improves the relevant limit, keep the design. Make any selected resource improvement a check that distinguishes the rejected expensive path at the source of the work, using operation counts or a precise structural bound when feasible, rather than only measuring the correct visible output or inventing a timing threshold.

If the budget is unknown, give a decisive measurement on a stated workload and how it changes the choice. Keep user constraints, estimates and proposed engineering targets distinct. Do not convert operation counts to elapsed time without measured throughput. Do not invent benchmark results, dates or arbitrary release cutoffs.

**Check in the project.** Find the site imposing a limit, retaining work or deciding when work resumes.

**Edit the saved plan where needed.** Connect the estimate to a concrete design limit or measurement and the action to take if it fails.

Only after checking and saving any correction, open this file alone:

[Next card](08-oracle.md)

---

## Card 10: 08-oracle

# Prove the tests could reject the wrong design

**Source checkpoint. First use a project tool, not an edit or another card.** Open the nearest real assertion or fixture and verify what it actually observes. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

Find the project's actual test harness and the nearest relevant fixture, registration or CI entry. **Inspect a relevant assertion.** Which rejected design would still pass it, and where would you observe the difference? If it is unavailable or unsuitable, name the gap and propose the smallest new fixture. Even when checks must remain manual or outside the contribution, specify a repeatable procedure. Do not invent an existing test or pretend to have run a planned one.

Turn the earlier discriminating input into a repeatable regression. Specify **setup → decisive action or injected fault → expected observable and independent oracle**. Give an independently worked expected value or an exact event sequence for the hardest behaviour, not just a test title or a property to measure. Check that the selected input does not accidentally hide the difference through symmetry, cancellation or a default. Which flawed design passes the easy case and fails this one? Add a check across the real user boundary, including the built or deployed artifact when it differs from source fixtures, and a compatibility control on the old path. If access is missing, make that a test still to perform. Measure at the source of the promised effect as well as the visible result. Count the underlying calls or contributions, not just the downstream representation. A correct display can hide repeated work. For a quantitative claim, state how error and omitted work would be counted.

For a stateful or iterative design, use a second independent check: vary the schedule, step size, ordering or workload and explain what must remain invariant or converge, and what error is tolerable. Test the actual end-to-end operation, not just the first preparatory slice.

Standard of proof, not a prescribed model: two cells isolated from the environment, initially at 40 and 10 °C, have heat capacities 2 and 3 J/K and conductance 0.2 W/K between them. For explicit one-second steps, the same old temperatures determine both updates. Transfer 0.2 × (40 − 10) = 6 J: expect 37 and 12 °C. The next transfer is 5 J, not 6 J (both stale) or 5.4 J (one stale). Checking only total heat would also accept doing nothing. Show both an individual result and an invariant from the actual problem.

Choose a few high-power tests, not a catalogue. Keep enough concrete detail for the implementer to write them without guessing what success means.

**Check in the project.** Locate and read a real assertion or fixture closest to the requested behaviour.

**Edit the saved plan where needed.** Amend the decisive test in the plan with the setup, action and exact expected result. Include the outcome that distinguishes the complete solution from the shortcut. Cross a real implementation boundary in the test. A unit test of just the first preparatory step cannot validate the final feature.

Only after checking and saving any correction, open this file alone:

[Next card](09-delivery.md)

---

## Card 11: 09-delivery

# Can each increment ship or be declined?

Walk one existing artifact, configuration or workflow through the intermediate states, not just the finished architecture. **Inspect the old reader or selector.** What will it do with state or output produced by the new version? Check mixed deployments where relevant. If safe rollback requires a drain, conversion or repair, make that a prerequisite before enabling the new path.

Order the work in independently testable slices: minimal reproducer and baseline, first end-to-end increment, remaining obligations before claiming success, then optional extensions. Each important slice needs an integration point, prerequisite, visible result and go/no-go check. Attach the strongest acceptance tests to the first slice that could fail them. Show how to stop or revert and what will remain usable. Identify the first irreversible step if there is one. Do not defer core correctness to post-release monitoring.

Keep the draft focused on the selected design, not the card order. Retain the pivotal code anchors, precise contract, discriminating example, failure handling and measurable gates. Remove speculative work, repeated risk lists and incompatible alternatives. Check the changed passages against the code.

**Check in the project.** Verify the existing entry or configuration that must still work when the change is off.

**Edit the saved plan where needed.** Correct the affected deployment and fallback steps in place. If an earlier correction invalidated a later milestone, change the milestone now. Keep independent assumptions and tests that still hold.

Only after checking and saving any correction, open this file alone:

[Next card](10-objection.md)

---

## Card 12: 10-objection

# Check the plan against the lines that could invalidate it

**Source checkpoint. First use a project tool, not an edit or another card.** Look for a real call site that breaks an assumption behind the revised plan. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

Inspect the narrow bodies behind two claims from the actual plan, not an unrelated configuration file. Do not rescan a whole file.

1. **Caller.** Check the exact argument order, conversion, branch predicate, timing and side effect your main operation relies on. Does the proposed input reach that code? Is there an intervening transformation? In which mode is the call skipped?
2. **Receiver.** Verify when that input was produced and what the receiver assumes. Is its version still valid? Inspect one fallback or secondary consumer that might apply the old rule. Follow the difficult case all the way to its visible result.

Work the example through the actual proposal. Correct incompatible terms, units, proofs of order, double counts and hidden assumptions in both the design and the tests. If the check cannot settle a decisive question, state exactly what measurement blocks that branch. Keep each checked fact beside the decision it changes in the final answer.

**Edit the saved plan where needed.** Fix the conflicting claims directly in the plan before the last check.

Only after checking and saving any correction, open this file alone:

[Next card](11-closure.md)

---

## Card 13: 11-closure

# Could another engineer execute the difficult case from this plan?

Take the **first increment claimed to meet the whole request**. Assume all simpler work has shipped. Now remove any helper, guarantee or extra information your proposed interface does not actually supply. Perform the decisive operation using only what remains. A label such as “sync”, “integrate”, “resolve conflicts” or “call the solver” cannot supply a missing rule.

For each required outcome, find the input, the rule producing it and the exact point where it becomes usable. Use the kind of proof the change needs:

- **Coupled calculations.** List the independent unknowns and match them to equations or update rules. A balance law may constrain a total without determining its parts. Do not prescribe an input that the system must solve for. Identify interactions and boundary conditions, solve the smallest coupled case, then use its result for the following step. All quantities derived from the same state must see a consistent version, including previously derived inputs and secondary effects.
- **Shared work.** Draw a short timeline for two participants. Identify the operation, ownership, the condition that makes transfer effective and the authoritative state visible then. Put the **last** change just before and just after this point. Prove neither schedule can omit or repeat an effect, even when an older action completes late. Check completion and errors separately: do they pass through the same guard? Who may still observe, mutate or stop the work?
- **Transformations.** Follow a small adversarial input through every stage. Can an earlier stage discard information the later one needs? If two results are individually correct, what ensures their combination is correct? Show the expected result when interrupted or when a resource fills up.

**Check a real dependency.** Inspect the upstream producer, downstream consumer or test that could contradict this execution. If it does, fix the mechanism and acceptance case together. Do not defer a necessary rule to an optional phase. Keep the executable case and its prediction for the final plan. If the interface is unverified, name precisely what to check and how each outcome changes the design.

**Edit the saved plan where needed.** Save the mechanism and acceptance case together. Do not lose earlier verified claims when making this correction.

Then open the final card from the route table alone, on a fresh turn.

---

## Card 14: final-review

# Will the complete answer work as one plan?

Read the original request and its latest clarifications, then read the current public text. Look across sections and follow the order in which the user would make decisions and do the work. Earlier cards may each be right within their section while relying on incompatible assumptions.

For a repository plan, skip the general check and use **Implementation design** below. For other routes use only the general check. In journal mode record the final finding as instructed. No journal for one-file or in-context reviews.

## General check

1. Pick a consequential item used in more than one place. Trace it from its first use to the final decision. Compare version choices, deployment conditions, data and measurement roles, resource limits, acceptance criteria, or the evidence status of a result where they recur. Start with a claim changed during review or one that could invalidate the recommendation. For a short answer, compare its single claim and any qualification directly with the user's requirement.
2. Walk a concrete case through the relevant sections. When an earlier gate blocks the current request, assume that gate passes for the purpose of testing any later promise the answer still makes. Pick the consequential failure, changed assumption, or combination of conditions most likely to expose a disagreement between sections. Follow it to the resulting action and user-visible state. Check separate cases when they could change the decision independently.
3. Repair every affected passage together. Carry forward any binding qualifier or detail established by an earlier card. If an observation is unavailable, state what remains unknown and which branch of the recommendation depends on it. Re-evaluate the concrete case using the edited answer.
4. For full and decision reviews, compare the original requirements against the condition list and the final text. Add any missed consequential condition to this card's record and check it before delivering. Resolve every `recheck` against the current answer and artifact. A condition supported only under a discarded option needs fresh evidence or a public qualification. For a necessary condition that fails, make the stop or fallback decision explicit.
5. In a plan, run the case as the person carrying it out, with the stated inputs and access. Identify the trigger, action, applicable deadline, and visible result or persisted state. If any of these is needed to choose a branch and the plan leaves it implicit, make it explicit or qualify the decision. For a decision, follow a failed or inconclusive first check to the next feasible action. Compare the opening recommendation with that branch; remove unsupported certainty. For a compact answer, use the single requested result and its decisive check.
6. Inspect every new **stop or switch rule** in the final wording. Could a case miss this proposed cutoff but still pass the user’s actual test? If so, it is not a necessary condition. Separate optional margins from release criteria, and remove any unjustified veto from the schedule and fallback too. Recheck the requested length and format.

A CLI plan may promise that invalid input leaves the user's CSV unchanged while instructing the implementation to stream rows directly into that file. Walk a valid first row followed by an invalid row through the full plan. Correct the publication step and the acceptance example together. A benchmark presents a similar conflict if the same workload decides which configuration wins and is then presented as independent release evidence. Trace when the result becomes visible and which decision it can change.

### When the deliverable is a plan

Keep the public plan organized around the decisions the reader must make, not the order of the cards. Lead with what to do next, why it beats the strongest alternative and what to defer. Connect each consequential step to a prerequisite, observable result and next decision. Show how a failed **or inconclusive** check changes the remaining work while preserving a usable fallback. Distinguish user requirements, measured facts, derived bounds and proposed timeboxes. Cut new work that has no time slot or displaces a required check. Keep future extensions out of the critical path. Replace superseded advice instead of appending exceptions. Give each decision rule one authoritative formulation, especially in the timeline and fallback. Remove duplicate checklists; keep enough detail to begin without another design meeting.

## Implementation design — repository only

**Do not restart the plan.** Read the updated file as an engineer about to implement it. Can you do the work using that text alone and the named project interfaces? Make the last repairs directly in the file. Preserve useful original detail; a different layout is not a reason to rewrite. These are checks, not mandatory headings:

1. **Decision.** Could the reader mistake a prerequisite for the actual feature? Identify the first increment that satisfies the request and a specific case that justifies it over the cheaper option.
2. **Fit.** Compare today's operation and its replacement at the decisive caller and consumer. Check the inputs, timing, new owner, old step that stops, other paths that still use it, and compatibility when disabled. Distinguish proposed names from inspected symbols.
3. **Mechanism.** Check the proposed operation on the worked case, including the next update. Replace an unexplained verb with an implementable rule, ordered pseudocode or equations. For coupled work, each unknown needs a determining rule; each contribution has one unit, reference and time of application. For independent parties, name the exact action that establishes order and work through a last change during a handoff, including a late return and loss of permission. For a transformation, derive the result at a representation boundary. Do not force irrelevant failure modes.
4. **Proof.** Can a broken solution pass the proposed tests? Repair the fixture, independent expected value or event sequence, actual observation points and legacy control. Match each separate promise to an observable result, including across real process or system boundaries where promised. Recompute examples with the specified inputs, conversion factors and tolerances.
5. **Delivery.** Can the implementer stop safely after each increment? Tie the decisive tests to the first change they protect. Include a realistic measurement, enforced resource bound, failure behaviour and rollback under mixed states.

Before saving, compare changed passages against the full original text from the start of the review. Did an earlier correct implementation choice, boundary condition or discriminating test disappear? Reinstate it where it matters unless evidence showed it was wrong or redundant. If a correction changed a premise, fix every dependent passage too. Do not replace concrete verified details with general recommendations. Remove duplicate advice, incompatible alternatives, speculative work and references to this process. Check the exact wording of success and failure conditions against the example; contradictory instructions are not fallback options. Do not add a section merely to demonstrate compliance.

**Save the remaining edits in the same file. Read back the saved plan. Return that plan verbatim**, not a new rendition or a description of the changes. If a requested action could not be completed, be clear about the limitation.
