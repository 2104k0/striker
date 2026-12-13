# Specify the hardest operation, not just its interface

**Source checkpoint. First use a project tool, not an edit or another card.** Check the real boundary that the proposed algorithm must replace. Check the actual lines behind a claim in the draft. If the exact definition was already checked, inspect its selector, caller or a test of the other branch. Do not repeat an uninformative read. If access is missing, qualify the premise and give the verification needed.

**Design for the full capability now.** State a precise interface and a sequence somebody could implement. Give one coherent choice, not a menu. If two meanings or owners could both fit the words, remove one. Choose a default with explicit limits instead of making the implementer choose again later. Which part of today's trace must stop? Inspect the call site for the operation you replace. Check actual versions, types, permissions, units and return conventions where they matter.

Pick the relevant kind of work:

- **Coupled calculations.** Define the independent state, rates and unknowns. Derive interactions once, in compatible coordinates. Include the missing coupling in the update, not just in a reported aggregate. Where do old inputs enter? When is the new state valid? Check two successive steps against the driver. Identify downstream computations whose assumptions now fail.
- **Shared or concurrent work.** State the identity and authority of each actor, the scope of each version and what is authoritative after failure. Where is the order enforced? Reusing an earlier result needs a freshness check. Demonstrate that delayed, repeated and final actions obey the rule, including paths that bypass the ordinary handler.
- **Other transformations.** State the input, intermediate state and update rule. Show exactly how to produce the next output. Account for the decisive conversion or exclusion.

**Make a prediction.** Pick the smallest legal input on which the full operation and an attractive shortcut should differ. Derive the promised result from the user's requirement or an independent rule, before using your proposed implementation to predict its output. Identify what the caller can actually observe. Preserve that prediction for the test.

**Check in the project.** Read the first consumer that would be wrong if the old assumption persisted. Replace, adapt or explicitly exclude it. Do not silently leave that combination enabled.

**Edit the saved plan where needed.** Replace the vaguest step in the draft with the actual transition: owner, inputs, update, old step disabled and result. Keep the equation or executable sequence there.

Only after checking and saving any correction, open this file alone:

[Next card](06-failure.md)
