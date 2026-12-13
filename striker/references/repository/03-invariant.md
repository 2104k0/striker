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
