# Specify the hardest operation, not just its interface

After this check only:

[Next card](06-failure.md)

**Design for the full capability now.** State a precise interface and a sequence somebody could implement. Give one coherent choice, not a menu. Which part of today's trace must stop? Inspect the call site for the operation you replace. Check actual versions, types, permissions, units and return conventions where they matter.

Pick the relevant kind of work:

- **Coupled calculations.** Define the independent state, rates and unknowns. Derive interactions once, in compatible coordinates. Include the missing coupling in the update, not just in a reported aggregate. Where do old inputs enter? When is the new state valid? Check two successive steps against the driver. Identify downstream computations whose assumptions now fail.
- **Shared or concurrent work.** State the identity and authority of each actor, the scope of each version and what is authoritative after failure. Where is the order enforced? Reusing an earlier result needs a freshness check. Demonstrate that delayed, repeated and final actions obey the rule, including paths that bypass the ordinary handler.
- **Other transformations.** State the input, intermediate state and update rule. Show exactly how to produce the next output. Account for the decisive conversion or exclusion.

**Next tool: project.** Read the first consumer that would be wrong if the old assumption persisted. Replace, adapt or explicitly exclude it. Do not silently leave that combination enabled.

**After that inspection: handoff 2 — replacement.** Complete a nontrivial transition using the actual constraint from handoff 1. Keep the owner, inputs, update and old step disabled. Include the equation, pseudocode or concrete sequence that makes the transition work. Only then open the linked file, alone.
