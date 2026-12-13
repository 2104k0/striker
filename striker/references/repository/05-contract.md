# Design one complete vertical slice

Use a real caller and consumer to locate the narrowest seam for the chosen approach. Inspect their signatures, data shapes and surrounding code. If necessary, inspect the registration, schema, binding or factory that makes the change reachable. Do not rely on an interface the caller never invokes.

Walk the proposed operation end to end. Give the primary owner, durable and transient state where relevant, input/output contract, ordering, validation and the point at which the result is committed or observed. Name exactly what moves, what is reused and what existing logic must not also run. If several components compute the same effect, explain how to avoid applying it twice.

Use a short signature, equation, state transition or pseudocode fragment where prose hides an ambiguity. Mark new names as proposals. Give the next implementer a concrete place to start; a list of new classes and nouns is not an integration plan.

[Next card](05b-operation.md)
