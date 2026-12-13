# Try to make the competing solution win

Build the strongest cheaper change on top of what already exists, not a straw-man rewrite. Compare it with the proposed design on the **same** concrete input and guarantee. Find the smallest case where both pass the ordinary example but behave differently. Trace each case through the relevant code or calculate the expected states. If both would work, identify the constraint or measurement that justifies extra machinery, or keep the smaller change.

Choose a provisional winner. If a later check rules it out, revisit only the affected comparison, contracts and tests in that check. Replace stale conclusions rather than starting an endless review. Explain why the other option loses, what evidence would reverse the decision, and what can still be reused. Distinguish a useful intermediate deliverable from the requested end state. A staged approach must say where the full behaviour first becomes possible.

[Next card](05-contract.md)
