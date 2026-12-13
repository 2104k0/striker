# Break the design between two steps

Pick a failure on the requested path, not a neighbouring feature. Trace last valid state → disruption → first action afterwards → observable outcome. Try a failure immediately before the decisive handoff and one immediately after. Can a partially computed result become current? Can the old owner still publish? Which effects must not happen twice?

For concurrent work, place a competing update **in the gap** and make it the last one. No later event will reveal the mistake. Identify the exact operation that prevents the gap or repairs it. Check the fallback, completion and permissions too. Losing an observer differs from losing the actor. A timeout does not prove an operation failed.

Standard of proof, not a prescribed architecture: a new index built from a snapshot can miss a deletion during the build. Reading a newer counter after the snapshot is unsafe. A snapshot tied to a log position plus retained changes from that same cut allows the builder to apply the deletion before switching readers. If retention expires, the builder must not publish the incomplete index. Find the equivalent boundary in this project.

Check the first call, a pause or interruption and the first call after restart where relevant. Identify which state must be initialized, retained, invalidated or reconstructed. If recovery proposes using prior work, show why it is still valid for the new inputs. Otherwise stop at the last consistent state and describe what the user sees. A failure policy that changes the normal guarantee must also change the acceptance condition.

**Check in the project.** Find the actual exceptional path or guard. Trace the effect through it and repair the weakest point. Keep the concrete failure and resolution for the plan.

**Edit the saved plan where needed.** Repair the failure path in the design and its test rather than appending a warning. A recovery claim needs both a retrievable state and a check on the actor allowed to use it. If work might already have happened, specify how to tell rather than blindly repeating it.

Only after checking and saving any correction, open this file alone:

[Next card](07-resources.md)
