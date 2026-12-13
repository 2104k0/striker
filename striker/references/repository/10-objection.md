# Check the plan against the lines that could invalidate it

**Source checkpoint. First use a project tool, not an edit or another card.** Look for a real call site that breaks an assumption behind the revised plan. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

Inspect the narrow bodies behind two claims from the actual plan, not an unrelated configuration file. Do not rescan a whole file.

1. **Caller.** Check the exact argument order, conversion, branch predicate, timing and side effect your main operation relies on. Does the proposed input reach that code? Is there an intervening transformation? In which mode is the call skipped?
2. **Receiver.** Verify when that input was produced and what the receiver assumes. Is its version still valid? Inspect one fallback or secondary consumer that might apply the old rule. Follow the difficult case all the way to its visible result.

Work the example through the actual proposal. Correct incompatible terms, units, proofs of order, double counts and hidden assumptions in both the design and the tests. If the check cannot settle a decisive question, state exactly what measurement blocks that branch. Keep each checked fact beside the decision it changes in the final answer.

**Edit the saved plan where needed.** Fix the conflicting claims directly in the plan before the last check.

Only after checking and saving any correction, open this file alone:

[Next card](11-closure.md)
