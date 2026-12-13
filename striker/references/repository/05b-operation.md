# Specify the hardest operation, not just its interface

**Inspect what the operation replaces and one downstream dependency on the old assumptions.** For the requested end state, show the order of work: actual inputs → unknowns and intermediate results → update → observable output. Say which part of today's trace is no longer run.

Choose the aspect carrying correctness. For a coupled computation, show which equations or dependencies are solved together, how each participant affects the others and which state advances once. For shared state, specify who can act, how conflicts are ordered or reconciled and which effects cannot be repeated. Prove claimed atomicity at the real boundary. For an algorithm, give its state and update rule and show how the next output follows.

**Work a nontrivial transition through to completion for the full capability.** Include a small equation, pseudocode or concrete sequence. Define each term once; don't leave an essential operation as an ellipsis, library name or “implement a solver”. If an old consumer would apply an invalid rule, adapt it, bypass it or reject that combination explicitly. An approximation needs its own validity conditions and a case that exceeds them. Do not present it as a required fix for every mode.

**Handoff 2 — replacement.** Complete the smallest executable description of the requested operation. The note should specify who performs the decisive update, the input it needs and the old step it replaces. Use the actual constraint from Handoff 1. Carry this contract into the failure case.

[Next card](06-failure.md)
