# Try to make the competing solution win

Build the strongest cheaper change on top of what already exists, not a straw-man rewrite. Compare it with the proposed design on the **same** concrete input and guarantee. Find the smallest case where both pass the ordinary example but behave differently. Trace each case through the relevant code or calculate the expected states. If both would work, identify the constraint or measurement that justifies extra machinery, or keep the smaller change.

If the feature appears to exist, find a supported execution that still violates the promise. Prefer reproducing that gap to adding a parallel implementation. Choose a provisional winner. If a later check rules it out, revisit only the affected comparison, contracts and tests in that check. Replace stale conclusions rather than starting an endless review. Explain why the other option loses, what evidence would reverse the decision, and what can still be reused. Distinguish a useful intermediate deliverable from the requested end state. A staged approach must say where the full behaviour first becomes possible.

**Check in the project.** Look for the strongest existing mechanism that could meet the requirement without your proposed change.

**Edit the saved plan where needed.** State the decision and the case that decides it in the plan. Preserve a cheaper option only if the choice actually depends on a named measurement.

Only after checking and saving any correction, open this file alone:

[Next card](05-contract.md)
