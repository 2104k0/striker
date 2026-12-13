# Break the design between two steps

After this check only:

[Next card](07-resources.md)

Start at the last valid state on the requested path. Interrupt the operation before and after the critical transition. Now take the first action after failure. Which partial effects could be mistaken for a complete result? Repair the design, not just its error message.

**If participants can proceed independently**, use the most dangerous schedule, not the most convenient one. Move the last change into the gap between participants. Assume there is no later change to reveal it.

- Does completion on one side prove the other side was already ready? An older read can finish after a transition yet still describe the state before it. What known point in the history does each participant hold?
- A new index built from a snapshot can miss a deletion during the build. Reading a newer counter after the snapshot is unsafe. One solution is a snapshot tied to a log position plus retained changes from that cut. If retention expires, do not publish the incomplete index. Another is to prevent concurrent changes while switching. Use the project's actual constraints to prove there is no uncovered interval.
- Delay an old result until after replacement, cancellation or loss of permission. Check the actor, a separate observer and a different process where applicable. Which old action is rejected and which must still be preserved? Follow expiry and cleanup to the **last retrievable copy**, not just the configured timeout. Losing an observer differs from losing the actor. A timeout does not prove an operation failed.

**For coupled updates**, change an input between stages and force the last stage to fail. Can the system expose fields from two different states? Reject or restore a coherent unit, including dependent caches and history. Do not mix a stale component with new results and call it a rollback.

**Next tool: project.** Find the actual exceptional path or guard. Trace the effect through it and repair the weakest point. Keep the concrete failure and resolution for the plan. Then open the linked file on its own turn.
