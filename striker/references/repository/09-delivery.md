# Can each increment ship or be declined?

Walk one existing artifact, configuration or workflow through the intermediate states, not just the finished architecture. Inspect the compatibility surface that is easiest to overlook. Check who can still consume the old representation, whether old and new implementations might coexist and whether disabling the new path is safe after it has produced real state.

Order the work in independently testable slices: minimal reproducer and baseline, first end-to-end increment, remaining obligations before claiming success, then optional extensions. Each important slice needs an integration point, prerequisite, visible result and go/no-go check. Attach the strongest acceptance tests to the first slice that could fail them. Show how to stop or revert and what will remain usable. Identify the first irreversible step if there is one. Do not defer core correctness to post-release monitoring.

Rebuild the draft around the selected design, not the card order. Retain the pivotal code anchors, precise contract, discriminating example, failure handling and measurable gates. Remove speculative work, repeated risk lists and incompatible alternatives. Check the rebuilt plan against the code once more.

[Next card](10-objection.md)
