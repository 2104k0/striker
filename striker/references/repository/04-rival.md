# Try to make the competing solution win

After this check only:

[Next card](05-contract.md)

Build the strongest cheaper change on top of what already exists, not a straw-man rewrite. Compare it with the proposed design on the **same** concrete input and guarantee. Find the smallest case where both pass the ordinary example but behave differently. Trace each case through the relevant code or calculate the expected states. If both would work, identify the constraint or measurement that justifies extra machinery, or keep the smaller change.

If the feature appears to exist, find a supported execution that still violates the promise. Prefer reproducing that gap to adding a parallel implementation. Choose a provisional winner. If a later check rules it out, revisit only the affected comparison, contracts and tests in that check. Replace stale conclusions rather than starting an endless review. Explain why the other option loses, what evidence would reverse the decision, and what can still be reused. Distinguish a useful intermediate deliverable from the requested end state. A staged approach must say where the full behaviour first becomes possible.

**Next tool: project, not another card.** Look for the strongest existing mechanism that could meet the requirement without your proposed change. After checking, open only the linked file above on its own turn.
