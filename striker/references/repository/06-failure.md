# Break the design between two steps

Open the implementation of a real lifecycle transition. Contrast normal initialization, pause, cancellation or reset with an actual exceptional path: interruption, rejected input, shutdown, ownership change, invalid intermediate state, or an unusual but supported operation. Select the failure that can invalidate the most important guarantee. Put it immediately before and immediately after the decisive handoff.

Trace **last valid state → disruption → first subsequent action → externally observable result**. Check upstream as well as downstream effects. If the operation is repeated, delayed or only partly committed, which effects must not happen again? Where authority can change, verify who can resume or modify the result. If no correct continuation is possible, specify a safe explicit failure instead of promising recovery.

Repair the weakest point in the design. Separate an expected lifecycle transition from permanent loss of a prerequisite. Specify how partially updated state and stale work are prevented from becoming current. Include the concrete failure trace and its resolution in the plan when this changes what must be implemented.

[Next card](07-resources.md)
