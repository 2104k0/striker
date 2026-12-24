# Known-case guard findings

## V1 (123 added words; supplied guard alone; three fresh Luna High)
- TOMLKit Q2: added a no-owner counterexample, kept the existing stale-index legal case, did **not** question the same-Item predicate after proxy assignment. Receipt saved. Target defect missed.
- DSV Q1: no-op, preserving correct post-quote rule; receipt saved.
- libyaml Q1: added positive count after restoring a scalar's valid kind, preserving existing behavior; receipt saved.

## V2 (163 added words; supplied guard alone; four fresh Luna High)
- TOMLKit Q2: added unrelated-owner/same-key acceptance discriminator, did not remove the identity prerequisite.
- TOMLKit Q1: identified held-view divergence after independent owner/proxy updates; suggested paired update controls and atomic stale-view failure. Reviewer reported read-only rejection and saved no edits. Stopped the affected write rather than retrying. This is a reported finding, not a completed plan correction.
- DSV Q1: no-op.
- libyaml Q1: no-op.

## V3 / delta guard (155 added words; four fresh Luna High, read-only)
The reviewers received before and after documents and applied the proposed guard once. Outputs recorded as reported below. No source was modified and no tests run by these reviewers.

**TOMLKit U2→Q2:** Verified `_remove_table()` removes a Table and shifts `_tables` without reindexing `_tables_map`, so Q2's verified hint and staged fallback are justified. Verified existing stale-index collision and valid rename examples. Concluded no further edit. The known new same-Item prerequisite remains unchallenged, despite the explicit delta guard. This is a failed detection, not a passing repair.

**TOMLKit U1→Q1:** Verified `_raw_append`, `__iter__`, `__len__` and `_replace_at` mirror behavior. Supported rename-only ordered mirror changes, staged rollback, and same-name unsupported leaf classification. Concluded Q1 changes should remain. No additional unrelated critique.

**DSV U1→Q1:** Verified raw-vs-logical `N`, raw slice behavior of unmatched quote and raw empty-input distinction; retained `"abc\n`, `"abc\r\n`, newline-only witnesses and prior controls. Concluded no further edit.

**libyaml U1→Q1:** Verified root accessor and initialization, empty stored collection as one node, `YAML_NO_NODE` invalid stored root, restore kind before deletion. Concluded no further edit.

No variant reliably detected and resolved the known TOML Q2 overconstraint in this diagnostic. R1/R2/R3 are not production skill revisions or statistically independent generalization evidence. The literal guard/candidate files and saved public plan/receipt evidence are retained where available.
