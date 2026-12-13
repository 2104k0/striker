# Are the inputs really compatible?

After this check only:

[Next card](03-invariant.md)

At the point where inputs meet, pick a contribution the design expects to reuse. Find where it was actually computed; a getter may only return a derived or cached value. If two contributors expose similar interfaces, check whether they really take the same path.

Trace two consecutive updates. Change a shared dependency between computation and use. Which version did each input already incorporate? Refreshing a price table does not update a subtotal converted using yesterday's rate. A second conversion could be just as wrong. A result delivered later can still reflect earlier inputs: check when work began, not just when it finished. For stateless code compare two input paths under different conventions.

Keep the producer and consumer, the conflicting versions or the protection that prevents a conflict, and the repair. If one value changes between phases, find every related value that has to change with it, including previously derived quantities. If a new operation needs different inputs, show where they come from. Passing an extra argument at the last call cannot fix the earlier computation by itself. Include the short example in the plan if it changes the design.

**Next tool: project, not another card.** Check the producer of a reused input or in-flight result against the version needed by its consumer.

**After that inspection: handoff 1 — current behaviour.** Complete one actual trace, including the version seen by the consumer and one subtle exclusion, transformation or ordering constraint. The note should give the decisive file/symbol, present behaviour and gap. Keep these details available for the next operation. Only then open the linked file, alone.
