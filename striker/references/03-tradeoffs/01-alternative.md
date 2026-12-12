# What is the strongest feasible alternative to the selected approach?

Find a feasible competitor that could win on a user criterion. Compare options under the same requirements, resources, operating conditions, and success measure. Include retaining the current design or changing one part when technically credible. If the user fixed a technology, look for a meaningful choice within those boundaries.

## Settle decisions that determine the available options

When choices depend on each other, identify the earliest unresolved decision that could change which options are feasible. State what each outcome would permit. Inspect the owning configuration, code, documentation, or a representative run to settle that prerequisite. Compare the dependent choices only once it is settled. If it remains open, give the viable recommendation under each condition and continue checks that do not depend on it.

After an upstream decision changes, remove options that no longer fit and revisit any recommendation or fallback that relied on them. For example, confirm that the target can load a dependency before comparing two libraries that use it. If loading fails, compare candidates that can run on the target.

## Compare the viable options

1. Name the exact user criterion at stake and the selected approach's claim about it. Choose the closest alternative that could plausibly do better on that criterion.
2. Make the alternative concrete enough to build or use. State its key components and the capability that carries the comparison. For an engine choice, for example, check that the candidate supports the needed simulation loop and describe how the application would integrate with it. Do not compare an ideal future design with a deliberately awkward implementation.
3. Predict which option should win, then compare the evidence for each. Reuse current evidence only if it covers the same workload and criterion. If the candidate fails a decisive requirement, say which one. If it wins, change the recommendation and revisit dependent claims.
4. If the answer assigns a fallback, identify the exact failure that would trigger it. Apply that failure to both options and trace shared prerequisites such as a runtime, provider, data source, or permission. A smaller program may fit the disk budget and still depend on the same unavailable native library. Tie the fallback to the failure it can handle and qualify any remaining uncovered condition.

For example, a team choosing hosted search might add a full-text index to its existing database before adopting a separate search platform. Compare both on the same catalog, query mix, latency target, and deployment limits. A vendor demo alone does not establish that either meets the target with the team's filters and update rate.

When the user asks about several paths, do not stop after disqualifying the least practical one. Give the strongest viable rival a fair design, identify the mechanism it improves, and test that claim against the same constraints. A rejected path may be the right next step under different evidence. Explain that switch without prescribing its implementation prematurely.

## Record before advancing

Write one entry in `review-log.md` with **target**, **check**, and **result**. Target the exact recommendation and user criterion. Check both concrete options against the same constraint and success measure, naming the source, measurement, or technical test and recording the prediction before its result. Result must state what was observed, whether the alternative is feasible, and the disposition. If a prerequisite changed, name the affected decision and which option became feasible or was eliminated. Update the user-facing body now if the competitor wins, if an assumed capability is disproved, or if unresolved evidence changes how firmly the answer can recommend one option. Otherwise record why the current recommendation survives.

[Next card](02.md)
