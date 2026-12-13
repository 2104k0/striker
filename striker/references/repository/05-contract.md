# Assign every effect exactly once

After this check only:

[Next card](05b-operation.md)

Inspect the real caller and consumer, their signatures and the registration or configuration that selects this path. Fit the smallest end-to-end change into these seams. Mark new names as proposals.

Choose one executable design, not a menu of incompatible options. For each supported mode, specify **what owns the update / what it consumes / which old step no longer runs / what observers see**. If the operation is pure, identify which transformation runs where. Separate the authoritative update from derived views for reporting or compatibility. Preserve unrelated public behaviour by default. If control can move, distinguish the object from a particular operation on it. Specify who may initiate, observe, change and retire the operation. Name the authority check that stops a stale participant, including at the final write. Keep a proposed fix for an existing defect separate unless the new operation would be wrong without it.

Test the boundary by tagging one contribution and following it all the way through. Does an aggregate already include what another component applies separately? Are two names for the same effect treated as two independent inputs? State the exclusion or replacement rule, not just “avoid duplicates”. Now inspect a **second consumer** that still expects the original contract, including a fallback or auxiliary calculation. Even if its inputs have the same type, can it use the new meaning? If not, replace it or reject that combination at a named boundary. Keep an ownership table or a few precise sentences in the plan where modes differ.

**Next tool: project, not another card.** Locate a different caller that depends on the old meaning and cannot silently switch. After checking, open only the linked file above on its own turn.
