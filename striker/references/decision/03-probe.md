# Which cheap check could change the decision?

Target the least-supported assumption that separates the contenders. If the decision is already settled, test its most consequential failure instead of prescribing unnecessary research.

1. Give the rival explanations different predictions. Choose the smallest representative input and an observation at the user's actual boundary that distinguishes them. Keep workload and conditions comparable. A correlation is a lead, not a cause. Prefer a controlled change over inspecting two metrics side by side.
2. Run the check when available and in scope. Otherwise specify a bounded probe: baseline, change, observable, pass/fail criterion and time limit. Distinguish a required outcome from a diagnostic signal. A gap in a whole-system percentile is **not** a cutoff for a single component. Compare matched end-to-end runs. Do not invent a numeric trigger when a comparative result would suffice. Include a counterexample the check must reject. Keep selection data separate from independent acceptance.
3. Specify what to do on pass, failure **and inconclusive evidence**. Identify the last reversible point. Apply the same failure to the fallback. When continuity matters, trace the **last acknowledged change before failure** and the **first new change after it** to one usable recovery state. Can both be recovered without the failed dependency? Accepting new work does not recover prior work. If the guarantee is missing, change the design or state the blocker.

Record what was observed versus proposed, the decision trigger and any unresolved condition. Put the switching rule in the answer, not just the log.

[Next card](04-sequence.md)
