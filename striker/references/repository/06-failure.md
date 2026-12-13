# Break the design between two steps

After this check only:

[Next card](07-resources.md)

Contrast normal initialization, pause, cancellation or reset with an actual exceptional path: interruption, rejected input, shutdown, ownership change, invalid intermediate state, or an unusual but supported operation. Select the failure that can invalidate the most important guarantee. Put it immediately before and immediately after the decisive handoff.

For a cross-component change, place a competing update **between** the steps. Now suppose it is the last update, so no later one will reveal its loss. Does either side know the other is ready, or has it only initiated the handoff? A local wait does not by itself prove remote readiness. Can you tell that an in-flight result was computed after that boundary? Does the protection still apply if this action ends the operation? A timeout does not prove that the effect never happened.

Trace **last valid state → disruption → first subsequent action → externally observable result**. Check upstream as well as downstream effects. If the operation is repeated, delayed or only partly committed, which effects must not happen again? Where authority can change, check identity and permission at each entry point. Can an old participant still publish after replacement or revocation? Distinguish losing an observer from losing the actor performing the operation. If no correct continuation is possible, specify a safe explicit failure instead of promising recovery.

Repair the weakest point in the design. Separate an expected lifecycle transition from permanent loss of a prerequisite. Specify how partially updated state and stale work are prevented from becoming current. Include the concrete failure trace and its resolution in the plan when this changes what must be implemented.

**Next tool: project, not another card.** Find the implementation of a real cancellation, reset, invalid-state check or competing update. After checking, open only the linked file above on its own turn.
