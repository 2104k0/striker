# Specify the hardest operation, not just its interface

Take the most consequential requested capability, even if it ships later. Open the mechanism it replaces and a downstream dependency on the old assumptions. Write the new operation in execution order with actual inputs, unknowns, intermediate results and one visible output. Show the difference from today's trace.

Choose the aspect that carries correctness. For a coupled computation, show which equations or dependencies are solved together, how each participant affects the others and which state advances once. For shared state, specify who can act, how conflicting work is ordered or reconciled and which effects cannot be repeated. Prove any claimed atomicity at the actual boundary, not just inside one call. For an algorithm, give its state and update rule and show how the next output follows.

**Work one nontrivial transition through to completion.** Include a short equation, pseudocode or concrete sequence in the plan. A library name, proposed class or “implement a solver” is not a mechanism. If the old path cannot participate safely, adapt or bypass it, or reject that case explicitly. State where the requested guarantee first holds; do not make it an optional extension.

[Next card](06-failure.md)
