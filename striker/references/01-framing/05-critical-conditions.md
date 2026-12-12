# What must hold for the answer to be usable?

Build the list from the user's latest request and its original constraints. Read those before reading the draft. A requirement omitted from the draft still belongs in the review.

## Perform the check

1. Extract the hard requirements. Include required deliverables, strict limits, supported cases, and promises about what survives failure. Resolve any conflicts with later clarifications. Compare this list with the current answer and repair omissions.
2. Walk the proposed decision from its premises to what the user will do. Add facts or assumptions whose failure could change the decision, disqualify an option, or leave a deliverable unusable. Give independent conditions separate IDs. A system can fit available memory and still miss its latency target. An alternative can meet both and depend on a runtime that fails on the target.
3. Give each condition a concrete failure observation or acceptance boundary. State the relevant context, version, or workload. Prefer the smallest check that could actually change the outcome. Include the requirements for a valid measurement when the plan will use one to make a decision.
4. Find two independent conditions that could fail together at one handoff, under the same load, or during one failure. Give the relevant IDs one shared scenario with a combined pass condition and identify the later check that should trace it. When conditions are independent in practice, pick the least-supported decisive premise and name the check that could settle it. Cite prior evidence when it covers the exact scope.

For example, a migration can require a ten-minute rollback and no loss of confirmed writes. Time a realistic rollback and trace a confirmed write made after cutover into the restored system. Taking a snapshot establishes neither guarantee on its own.

For a plan, distinguish **the decision that can be made now** from **the commitment that needs evidence**. Trace the dependencies between them. An unresolved upstream fact may rule out the proposed next step, change the experiment or leave only a provisional path. Do not treat a future test as proof that its premise holds.

## Record before advancing

If expanding a decision review, reconcile the existing IDs first; update them and declare only genuinely new conditions. Append each new declaration as `Condition C1: <requirement or claim and its test or failure condition>`, using a distinct ID. In the card's main fields, record the scenario, affected IDs, and which later card can check the open point. Correct any public omission established here. Continue with the next selected direction, using the IDs as work to close.

End of Framing. Follow the main protocol for the next selected direction.
