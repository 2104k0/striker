# Are the inputs really compatible?

At the point where inputs meet, pick a contribution the design expects to reuse. Find where it was actually computed; a getter may only return a derived or cached value. If two contributors expose similar interfaces, check whether they really take the same path.

Trace two consecutive updates. Change a shared dependency between computation and use. Which version did each input already incorporate? Refreshing a price table does not update a subtotal converted using yesterday's rate. A second conversion could be just as wrong. A result delivered later can still reflect earlier inputs: check when work began, not just when it finished. For stateless code compare two input paths under different conventions.

Keep the producer and consumer, the conflicting versions or the protection that prevents a conflict, and the repair. If a new operation needs different inputs, show where they come from. Passing an extra argument at the last call cannot fix the earlier computation by itself. Include the short example in the plan if it changes the design.

**Check in the project.** Check the producer of a reused input or in-flight result against the version needed by its consumer.

**Edit the saved plan where needed.** Repair the producer and consumer together. Leave one exact current trace in the plan: inspected symbol, input version, decisive constraint and effect.

Only after checking and saving any correction, open this file alone:

[Next card](03-invariant.md)
