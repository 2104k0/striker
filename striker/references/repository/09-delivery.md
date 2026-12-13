# Can each increment ship or be declined?

Walk one existing artifact, configuration or workflow through the intermediate states, not just the finished architecture. **Inspect the old reader or selector.** What will it do with state or output produced by the new version? Check mixed deployments where relevant. If safe rollback requires a drain, conversion or repair, make that a prerequisite before enabling the new path.

Order the work in independently testable slices: minimal reproducer and baseline, first end-to-end increment, remaining obligations before claiming success, then optional extensions. Each important slice needs an integration point, prerequisite, visible result and go/no-go check. Attach the strongest acceptance tests to the first slice that could fail them. Show how to stop or revert and what will remain usable. Identify the first irreversible step if there is one. Do not defer core correctness to post-release monitoring.

Keep the draft focused on the selected design, not the card order. Retain the pivotal code anchors, precise contract, discriminating example, failure handling and measurable gates. Remove speculative work, repeated risk lists and incompatible alternatives. Check the changed passages against the code.

**Check in the project.** Verify the existing entry or configuration that must still work when the change is off.

**Edit the saved plan where needed.** Correct the affected deployment and fallback steps in place. If an earlier correction invalidated a later milestone, change the milestone now. Keep independent assumptions and tests that still hold.

Only after checking and saving any correction, open this file alone:

[Next card](10-objection.md)
