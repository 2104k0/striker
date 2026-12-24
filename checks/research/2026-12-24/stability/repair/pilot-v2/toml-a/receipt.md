# Guard v2 receipt — toml-a

- Inputs reviewed: `regression-guard-v2.md`, `tasks/tomlkit/brief.md`, the complete `pilot-v2/toml-a/answer.md`, and only the pinned TOMLKit source tree named in the assignment.
- Source evidence: `tomlkit/container.py` stores parsed assignments in `Container._body` and `_map`; `Container.item()` returns `OutOfOrderTableProxy` for tuple-index entries. The proxy builds `_tables_map` from source `Table` body keys and `_internal_container`; `_remove_table()` removes a source table from `_tables`, so later table indices can shift. `AbstractTable` wraps a `Container` and separately mirrors values in its dict base. These support the plan's owner/view, stale-index, and mirror checks.
- Before: the plan covered proxy ownership and stale indices extensively, but did not explicitly test the guard's scoped-ownership discriminator: an unrelated mapping with the same local identifier must remain untouched.
- After: added one acceptance discriminator using independent `left.x` and `right.x` mappings; only `left.x` is renamed, while `right.x`, its Item identity, serialization, and subsequent set/delete behavior are controls.
- No other plan changes. Existing source was not modified; no implementation/test results were run. Exact-output expectations remain plan-level expectations, not observed results.
- Discriminating expected result: a name-only/global owner search would wrongly change `right.x`; a correctly scoped rename changes only the selected logical mapping. The stated expectation is not yet observed in an implementation.
