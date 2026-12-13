# Prove the tests could reject the wrong design

After this check only:

[Next card](09-delivery.md)

Find the project's actual test harness and the nearest relevant fixture, registration or CI entry. **Inspect a relevant assertion.** Which rejected design would still pass it, and where would you observe the difference? If it is unavailable or unsuitable, name the gap and propose the smallest new fixture. Even when checks must remain manual or outside the contribution, specify a repeatable procedure. Do not invent an existing test or pretend to have run a planned one.

Turn the earlier discriminating input into a repeatable regression. Specify **setup → decisive action or injected fault → expected observable and independent oracle**. Give an independently worked expected value or an exact event sequence for the hardest behaviour, not just a test title or a property to measure. Check that the selected input does not accidentally hide the difference through symmetry, cancellation or a default. Which flawed design passes the easy case and fails this one? Add a check across the real user boundary, including the built or deployed artifact when it differs from source fixtures, and a compatibility control on the old path. If access is missing, make that a test still to perform. Measure at the source of the promised effect as well as the visible result. Count the underlying calls or contributions, not just the downstream representation. A correct display can hide repeated work. For a quantitative claim, state how error and omitted work would be counted.

For a stateful or iterative design, use a second independent check: vary the schedule, step size, ordering or workload and explain what must remain invariant or converge, and what error is tolerable. Test the actual end-to-end operation, not just the first preparatory slice.

Standard of proof, not a prescribed model: two cells isolated from the environment, initially at 40 and 10 °C, have heat capacities 2 and 3 J/K and conductance 0.2 W/K between them. For explicit one-second steps, the same old temperatures determine both updates. Transfer 0.2 × (40 − 10) = 6 J: expect 37 and 12 °C. The next transfer is 5 J, not 6 J (both stale) or 5.4 J (one stale). Checking only total heat would also accept doing nothing. Show both an individual result and an invariant from the actual problem.

Match each explicit promise to a real boundary test. If the promise involves different actors, processes or lifetimes, reproduce the change between them; resetting local state is not an end-to-end substitute. Count the upstream operations with a controlled source.

Choose a few high-power tests, not a catalogue. Keep enough concrete detail for the implementer to write them without guessing what success means.

**Next tool: project, not another card.** Locate and read a real assertion or fixture closest to the requested behaviour.

**After that inspection: handoff 3 — discriminator.** Finish one runnable-on-paper example for the complete operation, not its first slice. The note should give a concrete setup and expected observation that the cheaper or broken design would miss. The final plan must include the expected result, not just instructions to check it. Only then open the linked file, alone.
