# Is a supposedly raw input already carrying an assumption?

At the point where inputs meet, pick a less obvious contributor that the design proposes to reuse unchanged. **Open its producer now, not only the call that consumes it.** Follow helpers far enough to find which state, defaults and transformations were used. Contrast with a second contributor or the subsequent reader. Include a binding, callback or indirect update if one exists.

Construct a concrete before/after case: change a shared dependency between computation and use. Could either input already include an effect the new layer will apply again, or still refer to the old version while the other sees the new one? In a synchronous program, order can still matter. In an asynchronous one, a correct read followed by a correct write is not necessarily a correct transaction.

Choose the point that fixes the meaning of the whole result. State what is sampled, recomputed, versioned or invalidated there, and how the existing consumer stays correct. If the current code already guarantees consistency, identify the mechanism and keep it. Surface a consequential discrepancy in the plan with both ends of the code path.

[Next card](03-invariant.md)
