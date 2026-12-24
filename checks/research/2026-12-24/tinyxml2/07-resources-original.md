# Bound the whole operation

Identify the limiting resource on the real path. Inspect the loop, retention policy, allocation, scheduling or configuration that controls it. Define the size of the work and how it can grow. Include a realistic worst mix: skewed input, a slow consumer, multiple active instances, or an expensive fallback if relevant.

Derive the dominant time, space or operational cost from the loops or data retained, not the algorithm's name. Count setup, iterations and limits separately. Include the work around the core algorithm, and account for what remains pending while the system is blocked. Name a bound, the mechanism enforcing it and the observable behaviour at exhaustion. A faster kernel does not prove a system-level latency promise. Check numbers together: could the configured defaults violate the proposed bound even with a healthy system?

If the budget is unknown, give a decisive measurement on a stated workload and how it changes the choice. Keep user constraints, estimates and proposed engineering targets distinct. Do not convert operation counts to elapsed time without measured throughput. Do not invent benchmark results, dates or arbitrary release cutoffs.

**Check in the project.** Find the site imposing a limit, retaining work or deciding when work resumes.

**Edit the saved plan where needed.** Connect the estimate to a concrete design limit or measurement and the action to take if it fails.

Only after checking and saving any correction, open this file alone:

[Next card](08-oracle.md)
