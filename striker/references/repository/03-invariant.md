# What must remain true even when the obvious demo passes?

Derive the smallest domain rule that makes the result correct **independently of the current code**. Choose a representation a reviewer can check: a conservation relation, transition rule, ordering property, identity or resource bound. Define what the terms mean and under which assumptions the rule holds. A cached summary or convenient proxy may be insufficient to determine the next state.

Inspect where the actual code converts, combines or indexes these values. Verify the conventions that change the answer: for instance units and reference frames, precision, version/identity, cardinality or ordering. Check the signs and direction of the transformation. Trace a nontrivial tiny input to an expected result without using the proposed implementation as the oracle.

Ask whether two distinct underlying states could give the same summary but different future results. If so, identify the missing information or the guarantee you must restrict. State explicitly where the rule fails, including external inputs, loss, approximation or invalid data as applicable.

Keep the decisive rule, the small example and its design consequence. Do not equate exposing a derived value with implementing the behaviour that should produce it.

[Next card](04-rival.md)
