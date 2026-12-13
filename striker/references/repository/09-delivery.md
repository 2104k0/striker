# Can each increment ship or be declined?

Walk one existing artifact, configuration or workflow through the intermediate states, not just the finished architecture. Inspect the compatibility surface that is easiest to overlook. Check who can still consume the old representation and whether disabling the new path is safe after it has produced real state.

Order the work in independently testable slices: minimal reproducer and baseline, first end-to-end increment, remaining obligations before claiming success, then optional extensions. Each important slice needs an integration point, prerequisite, visible result and go/no-go check. Attach the strongest acceptance tests to the first slice that could fail them. Name the first irreversible step, how to stop or revert, and what will remain usable. Do not defer core correctness to post-release monitoring.

Rebuild the draft around the selected design, not the card order. Retain the pivotal code anchors, precise contract, discriminating example, failure handling and measurable gates. Remove speculative work, repeated risk lists and incompatible alternatives. Finish with the shared final review.

End of Repository. Continue with the final card in the main protocol.
