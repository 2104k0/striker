# What causal link produces the promised result?

Choose the least-supported handoff behind a promise that could change the recommendation. If Framing identified a shared scenario at this handoff, start there. A budget calculation can provide an input to the trace. The check here is what actually reaches the next step.

## Perform the check

1. Pick a concrete input and a user-facing entry point. Follow it through the smallest useful chain to the expected output or state change. At each decisive boundary, name the data, state, or timing that leaves one part and what the next part actually consumes. Find where the proposed change is supposed to create the promised difference.
2. State what observation you expect at the handoff and what would make you revise the recommendation. Trace one feasible omission, delay, or failure if the promise still applies under it. For a diagnosis, name a plausible competing cause and an observation that separates it from the current explanation.
3. Seek the smallest decisive check. Run it on an available example, inspect the owning code and its real caller, or trace concrete values through the specified mechanism. If the link is only proposed, label your trace as a prediction. When a check disagrees with the draft, find the first boundary where expected and actual behavior separate.

A library that emits partial results can sit behind a wrapper that buffers the entire response. Compare when the first fragment leaves the library with when the normal client receives it. A unit check on the library alone cannot establish the user's time to first output.

For a proposed optimization or intervention, localize the first divergence. Compare a representative case with a controlled variation that changes just the suspected link. State which other failures this cannot fix. An observed correlation, a component average or one slow trace alone does not establish a population-level cause.

## Record before advancing

Record the named input, expected observable, the source or action at the deciding link, and the actual finding. Correct the mechanism, restrict the promise, or name the missing evidence if the link remains unresolved.

[Next card](02.md)
