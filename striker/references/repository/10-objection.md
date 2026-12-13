# What would make a maintainer reject this plan?

Attack the strongest factual claim about today's code and the strongest claim about the proposed end state. Do not review the outline again.

**Look for contrary evidence in the repository before advancing.** A statement like “fixed”, “always”, “missing” or “the only writer” should survive a search for indirect writes, registrations, feature flags, defaults and tests. Read the relevant body, not just the match. If the search is inconclusive, narrow the statement. In particular, check that a proposed failing test would not already pass on the current path.

For the proposal, try a supported case that has the same apparent summary as the happy path but a different required next result. Check the first boundary the reader would hit: do the proposed inputs actually determine that result? Recalculate the number, ordering or branch that decides it. If two sections give the same operation different owners or assumptions, reconcile them.

Revise affected steps and tests before final review. Keep only the objections that change the engineering decision; do not append an audit trail.

End of Repository. Resume the main protocol and finish any queued directions before final.
