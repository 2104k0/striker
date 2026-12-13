# Assign every effect exactly once

Inspect the real caller and consumer, their signatures and the registration or configuration that selects this path. Fit the smallest end-to-end change into these seams. Mark new names as proposals.

Choose one executable design, not a menu of incompatible options. For each supported mode, specify **what owns the update / what it consumes / which old step no longer runs / what observers see**. If the operation is pure, identify which transformation runs where. Separate the authoritative update from derived views for reporting or compatibility.

Test the boundary by tagging one contribution and following it all the way through. Does an aggregate already include what another component applies separately? Are two names for the same effect treated as two independent inputs? State the exclusion or replacement rule, not just “avoid duplicates”. Keep an ownership table or a few precise sentences in the plan where modes differ.

[Next card](05b-operation.md)
