# Engineering plan: opt-in `rename_key`

## Repository-grounded design

Add an opt-in `rename_key(old: str, new: str) -> None` operation to the mapping-facing TOML objects: `TOMLDocument`/`Container`, `Table`, and `InlineTable`; make the same operation available on `OutOfOrderTableProxy`, since `item()`/lookup can return that logical table view. Keep the existing mapping APIs unchanged. The relevant implementation is concentrated in `tomlkit/container.py` (`Container._map`, ordered `_body`, replacement/removal, and `OutOfOrderTableProxy`), with public wrappers in `tomlkit/items.py` (`AbstractTable`) and `TOMLDocument` inheriting `Container` directly. `Key`/`SingleKey` in `items.py` already separate the logical key string from its serialized spelling and retain the key/value separator in `Key.sep`.

Implement the operation as a key-token substitution, not as `value = mapping.pop(old)` followed by assignment. That common mapping recipe loses source position and trivia, and can rebuild/detach the item. Normalize `new` as a *single* logical key (`SingleKey(new)`, so a dot in `new` means a literal key character, not a request to create a dotted path). Its existing constructor selects a bare spelling when legal and quotes/escapes otherwise. Retain the old key's separator (`sep`) and replace only the serialized key spelling. Keep the existing `Item` object and body slot, including its value trivia, comments, whitespace, and original location.

## Implementation sequence

1. **Define and document the public contract.** Add methods and type annotations/docstrings on `Container`, `AbstractTable`, and `OutOfOrderTableProxy`; `TOMLDocument` then inherits the `Container` method. Keep the method out of `__setitem__` and other existing paths. Document that this renames a leaf assignment key in the receiver's logical mapping, not a table header or AoT header, and that strings are logical key names rather than pre-quoted TOML fragments.

2. **Validate inputs before mutation.** Reject non-`str` arguments with `TypeError` before lookup or mutation. Resolve `old` using current logical mapping semantics and raise `NonExistentKey(old)` when absent. Check `old == new` after confirming the old entry exists; return without touching anything. Reject a destination already present in the same logical mapping with `KeyAlreadyPresent(new)`. Perform all checks before changing a key, body slot, or proxy bookkeeping. Use a single `SingleKey(new)` token so the spelling is always a valid TOML key; preserve the old key's `sep`.

3. **Classify supported entries.** The stored item for the selected mapping entry must be an assignment value: scalar, array, or inline table. A `Table` or `AoT` entry represents a regular table-header or array-of-tables key and must raise `ValueError` without change. Do not confuse an inline table value with a regular table: `InlineTable` is supported. Preserve the existing key's dotted status/layout where it denotes a leaf of a dotted assignment; replace only the leaf token, leaving the dotted prefix, inter-key spacing, assignment separator, item and its trivia intact. Do not flatten or reconstruct the parent mapping.

4. **Update an ordinary `Container` in place.** Find the exact stored key and body index through `_map`; preserve the `_body` index and item identity. Replace the old key object at that one body position with a key whose final logical component is `new`, preserving the existing key representation's prefix/dotted layout and `sep`. Rebuild or update `_map` so the old logical key is removed and the new logical key resolves to the same body position. Update the dict-compatible mirror (`dict` keys) used by `Container` consistently. Do not call `_replace_at`: it is a value-replacement routine and can null later out-of-order parts/reposition entries, unlike this operation. Clear/invalidate `_validation_cache` when key identity changes and update `_out_of_order_keys` as needed so subsequent out-of-order validation does not retain stale key references.

5. **Handle `OutOfOrderTableProxy` against its owning parts.** A proxy's `_internal_container` is a merged logical view, while rendered data lives in one or more live `Table` objects in `_tables`; renaming only the merged copy is incorrect. Resolve the old key's part indices from `_tables_map`, check support/collision against the merged logical mapping, then rename the actual leaf assignment in each owning part that contributes the logical old key. If duplicate fragments represent the same logical table entry, preserve the proxy's established first-occurrence semantics and remove/rename only the fragments that the existing proxy mapping says contribute that logical key; do not silently create a second logical key or collapse unrelated content. Update each affected real part's `Container` in place, then update `_tables_map`, `_internal_container`'s key map/body reference, and the proxy's dict mirror so the same proxy immediately exposes `new` and no longer exposes `old`. If this proxy is itself nested, propagate the same live-object mutation rather than operating on an isolated merged copy; preserve `_parent` relationships. Keep any unrelated table-fragment positions and values unchanged.

6. **Keep the operation atomic.** The normal-path edits should have no expected failure after validation. For proxy operations spanning multiple part containers, stage the proposed replacement key objects and complete all type, collision, supported-item, and owner-resolution checks first. Apply mutations only after preflight succeeds. If the implementation cannot guarantee the no-failure commit phase, use a small rollback snapshot of only the affected mapping metadata/key slots, not a deep copy/replacement of the user document. Any raised exception must leave `dumps(document)` and all involved logical mapping key sets/values unchanged.

7. **Cover dotted assignments and presentation.** Parser-built dotted keys can be represented as nested super tables and leaf entries, and table rendering uses stored `Key` objects and dotted/super-table state. The operation must work through the *logical table* returned by lookup, changing the leaf assignment while retaining its current dotted prefix/layout. Exercise parsed examples and authored `table()`/`inline_table()` instances. Preserve a parsed key's existing whitespace around dots and `sep`; new key spelling should be canonical for the new logical string, but no other source text changes.

8. **Document and type-check.** Add the API to the relevant API documentation (`docs/api.rst`) and method docstrings. Update typing coverage/stubs if the project has any applicable public typing declarations. Run formatting/lint/type checks configured in `pyproject.toml`/`tox.ini` and the full existing test suite; no existing method or serialization behavior should change.

## Acceptance tests

### Basic behavior and item preservation

- On a parsed document, rename a scalar key and assert old membership is false, new membership is true, the returned value is unchanged, and the exact `Item` object obtained before the call is still the item obtained at the new key.
- Repeat for an array and an inline-table value; verify array order/content and inline-table contents remain unchanged.
- Assert the serialized output differs only in the renamed key token. Include comments, indentation, unusual whitespace, and a non-default assignment separator around/after the key; assert unrelated bytes, entry order, comments and whitespace are identical.
- Rename a key to a value requiring a quoted TOML spelling (spaces, Unicode, punctuation, and a literal dot); assert it serializes as a valid single key and round-trips through `loads()` with the same logical key/value. Also rename to a legal bare key and verify the expected bare spelling.
- Assert unrelated entries retain their original order and their key/value object identities.

### Dotted and nested mapping cases

- Parse a dotted assignment such as `outer . leaf   = 7` with representative accepted spacing; obtain `outer` through the public lookup path and rename `leaf` to a quoted spelling. Assert the existing dotted prefix/layout and separator are retained and reparsing yields `outer[new] == 7` with no `outer[leaf]`.
- Cover a nested ordinary table and a dotted/super-table logical mapping, ensuring only the receiver's leaf key changes and no header is rewritten.
- Cover an inline table nested as an assignment value and rename a member through that `InlineTable` object; verify inline formatting, commas, spaces and sibling order are retained.

### Out-of-order table views

- Parse a valid document with discontiguous declarations of the same table, look it up to obtain an `OutOfOrderTableProxy`, and rename an assignment that belongs to a later part. Assert both the rendered owning source part and the already-held proxy reflect the new key immediately; dump/reparse and verify the merged logical result.
- Cover a key in the first part and a nested key reached through a proxy (`_parent` path). Assert all live owning parts change appropriately, the old key is absent in both the current view and parent view, and unrelated part headers/entries/order remain unchanged.
- Attempt a colliding destination in an out-of-order view; assert `KeyAlreadyPresent`, exact serialization unchanged, and all old/new membership and values unchanged in the proxy, real parts, and parent logical view.

### Errors, no-ops, and atomicity

- Missing `old` raises `NonExistentKey`; a destination collision raises `KeyAlreadyPresent`; both preserve exact dump and mapping contents.
- `old == new` for an existing key is a true no-op (same serialization, item/key identities and order). For a missing same-name key, retain the missing-key exception.
- Non-string `old` or `new` raises `TypeError` before mutation. Include booleans and arbitrary objects to guard against accidental coercion.
- Renaming a regular table header or an AoT key raises `ValueError`; serialization and logical mappings stay byte/value-identical. Confirm inline tables remain supported, distinguishing them from regular tables.
- After each failure, assert exact `dumps()` equality and identical key sets, values, order and item identities in every affected mapping. Then perform a successful rename on the same objects to show no stale map/cache state remains.

### Regression and verification

- Run all existing tests first and after implementation; add focused tests alongside container/table mutation tests. Run tests with coverage for both `Container` and proxy branches.
- Round-trip all successful cases through `loads(dumps(doc))`; assert logical values and key spelling. For cases where formatting is part of the requirement, compare exact expected text, not just parsed values.
- Exercise repeated renames (`a -> b -> quoted key`) and subsequent ordinary set/delete/lookups on both the original mapping and retained proxy to detect stale `_map`, dict mirror, validation-cache, or `_tables_map` state.
- Verify an invalid rename does not trigger a partial change even when it targets a discontiguous proxy and one contributing part is a supported assignment while another related part contains a header/table structure.

## Main risks / design checks

- A naïve mapping pop-and-insert changes order and formatting and may rebuild the item.
- Updating only `OutOfOrderTableProxy._internal_container` leaves serialized source unchanged; updating only real parts leaves the retained proxy stale.
- A dotted key is not equivalent to a header; preserve its prefix and mutate only the logical leaf assignment.
- `Table` and `AoT` are both `Item`s but are not supported values for this API; `InlineTable` is explicitly supported.
- Keep `Key.sep`, body positions, comment/trivia, `_map`, the dict mirror, validation cache and proxy maps synchronized. These are the integrity invariants the focused tests should enforce.
