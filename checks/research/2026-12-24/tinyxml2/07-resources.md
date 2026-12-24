# Bound the whole operation

Identify the limiting resource on the real path. Inspect the loop, retention policy, allocation, scheduling or configuration that controls it. Define the size of the work and how it can grow. Include a realistic worst mix: skewed input, a slow consumer, multiple active instances, or an expensive fallback if relevant.

Derive the dominant time, space or operational cost from the loops or data retained, not the algorithm's name. Count setup, iterations and limits separately. Include the work around the core algorithm, and account for what remains pending while the system is blocked. Name a bound, the mechanism enforcing it and the observable behaviour at exhaustion. A faster kernel does not prove a system-level latency promise. Check numbers together: could the configured defaults violate the proposed bound even with a healthy system?

Before accepting the derived cost, test whether the dominant work is actually necessary. Find one strongest cheaper mechanism using the project's real responsibilities, ordering, data or reuse opportunities. If independent input/workload dimensions multiply, look for information or work that is recomputed without changing the observation it supplies; do not assume a cache or any particular algorithm. Trace the alternative through the same correctness case, including compatibility and new overhead, and derive its complete cost. Prefer the less costly mechanism when it meets the same guarantees without a material tradeoff; otherwise state the evidence or constraint that favors the existing design. If neither improves the relevant limit, keep the design. Make any selected resource improvement a check that distinguishes the rejected expensive path at the source of the work, using operation counts or a precise structural bound when feasible, rather than only measuring the correct visible output or inventing a timing threshold.

If the budget is unknown, give a decisive measurement on a stated workload and how it changes the choice. Keep user constraints, estimates and proposed engineering targets distinct. Do not convert operation counts to elapsed time without measured throughput. Do not invent benchmark results, dates or arbitrary release cutoffs.

**Check in the project.** Find the site imposing a limit, retaining work or deciding when work resumes.

**Edit the saved plan where needed.** Connect the estimate to a concrete design limit or measurement and the action to take if it fails.

Only after checking and saving any correction, open this file alone:

[Next card](08-oracle.md)
