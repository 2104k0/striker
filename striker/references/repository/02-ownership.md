# Who can change the result, and in what order?

Take the value that crosses the first changing boundary. Search now for other writers, readers, derived copies and bypasses. Verify mutable values through registration, callbacks or bindings as well as direct assignments. Inspect a second path outside the obvious module: a different caller, initialization/reset, alternate implementation, lifecycle hook, test or configuration. Check actual execution order, not declaration order.

Build the smallest state map that can expose a mistake: **authoritative value → producer and version → transformation → consumer and time of use**. Distinguish shared state from local copies, input from derived result, and the original source from things already included. If there are multiple writers, name who arbitrates. Follow the first non-default case through that map.

Correct the draft where moving or duplicating one update would make another consumer see a missing, repeated, stale or incompatible value. State what must change together and what stays on the existing path.

[Next card](02b-inputs.md)
