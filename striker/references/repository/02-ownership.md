# Which state do the callers actually use?

After this check only:

[Next card](02b-inputs.md)

Verify the entry from the previous card and follow it to the visible effect. Distinguish invocation order from completion order. If a call is not awaited, check what the next statement can observe. Pick the value at the first changing boundary. Search for writes, registrations, bindings and derived copies. Look beyond direct assignments: an apparently fixed value might be changed through another interface. Find the branch that would select a different owner. Do not fix that branch instead of the one the user asked about. Verify execution order in the driver; declaration order alone is not enough.

Sketch one concrete trace of **writer → transformation → reader → effect**. Mark the source of truth, where copies live and which version each reader sees. Follow the most consequential non-default case through that map. Trace a separate entry if another promise changes the owner, contract or visible effect. If two writers compete, find the actual arbiter or label the gap. A shared record does not make the work that produced it transferable.

Keep this account of today's execution separate from the proposed sequence. If you change the ordering later, name the affected consumer and how to migrate it.

**Next tool: project, not another card.** Check who actually invokes the writer and the reader, and in what order. After checking, open only the linked file above on its own turn.
