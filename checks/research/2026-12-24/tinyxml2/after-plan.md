# Engineering plan: `XMLNode::SpliceChildren`

## Scope and contract

Add the public member to `XMLNode` in `tinyxml2.h`:

```cpp
bool SpliceChildren(XMLNode* first, XMLNode* last, XMLNode* afterThis = 0);
```

The receiver (`this`) is the destination parent. `first` through `last` are an inclusive, contiguous range in one source parent's child list. The operation moves the existing node objects, in order, to the destination's front when `afterThis == 0`, otherwise immediately after the destination child `afterThis`. It performs no cloning, allocation, deletion, or document change. Return `true` for a valid splice, including an already-correct/no-op placement; return `false` for invalid input or a move that would make a cycle. Every rejection must leave both lists and all links unchanged.

Document the contract next to the declaration, including range inclusivity, null-anchor/front behavior, same-document requirement, return value, and preservation of node identity. Clarify that a non-null anchor must be a direct child of the receiver and cannot be in the moved range. Keep the existing insertion method declarations and behavior unchanged.

## Source facts that shape the change

At pinned HEAD `57eea48c5bfc354ac45d53b2eb499e66c80d63e0`, `XMLNode` stores `_document`, `_parent`, `_firstChild`, `_lastChild`, `_prev`, and `_next` in `tinyxml2.h`. Public sibling and parent accessors expose the same topology. Existing `InsertFirstChild`, `InsertEndChild`, and `InsertAfterChild` are implemented in `tinyxml2.cpp` and use `InsertChildPreamble`; that preamble calls private `Unlink` for a linked node, or `MarkInUse` for an unlinked node. `Unlink` updates the old parent's ends and adjacent siblings, then clears the detached node's parent/prev/next. `DeleteChild` calls `Unlink` and then destroys the node, so it must not be used by a move.

The existing insert methods take one node at a time. After validating the entire request and recognizing no-ops, the implementation can safely reuse them by processing the range from `last` backward to `first`: insert each node at the front for a null anchor, or after the unchanged external anchor. Backward order preserves the range's original order, including for same-parent reorders. Existing single-node insertion tests in `xmltest.cpp` cover intra-document moves. `XMLDocument::MarkInUse` only handles detached nodes tracked as unlinked; the validated range is linked, so `InsertChildPreamble` will use `Unlink` and will not enter the detached-node path.

## Implementation sequence

1. **Validate without mutation.** Reject null `first`/`last`, nodes whose `_document` differs from the receiver's `_document`, and endpoints that do not have the same non-null `_parent`. Retain the source parent pointer. Walk forward from `first` through `_next` until `last`; reject if `last` is not reachable before the chain ends. This proves an inclusive forward contiguous range and prevents accepting reversed endpoints.
2. **Validate the insertion position.** If `afterThis` is non-null, require its `_document` to match and its `_parent == this`. While walking the range, reject if `afterThis` is encountered. (With a well-formed tree, matching document plus direct-parent check is sufficient; the explicit range test makes the contract direct and avoids self-relative insertion ambiguity.)
3. **Reject cycles before writes.** A cycle is possible exactly when the destination receiver is inside one of the moved nodes' subtrees. Since the validated range consists of siblings under one `sourceParent`, do not walk the receiver's full `_parent` chain once per moved node: that repeats the same ancestry work and gives O(R × D) checks for range length R and destination depth D. Instead walk `this` and its `_parent` chain once. A moved node on that chain, if any, must be a direct child of `sourceParent`; scan the already-validated range once to see whether that ancestor lies from `first` through `last`. Reject if found. If no such ancestor is in the range, no moved node can contain `this`. This takes O(D + R) pointer visits, uses O(1) auxiliary space, and still detects self/descendant insertion and a range containing an ancestor of the destination. A source-parent/destination equality is not itself invalid: it is an in-parent reorder.
4. **Recognize no-op placement.** Before detaching, treat a range already at the requested position as success with no writes: for front, `first == this->_firstChild`; for an anchor, `first == afterThis->_next` (and the anchor cannot be within the range). This preserves list links and avoids needless churn. Include any equivalent after-detach position case only if tests demonstrate it is needed; do not misclassify moving a range after its own predecessor as a real change.
5. **Reuse existing insertion primitives after validation.** Starting at `last`, save the current node's `_prev` before moving it. Insert the node with `InsertFirstChild` when `afterThis == 0`, otherwise `InsertAfterChild(afterThis, node)`. Continue backward through the saved predecessor pointers until `first` has been inserted. These calls use the existing `InsertChildPreamble`/`Unlink` path for already-linked nodes and update source/destination endpoints; backward processing keeps the moved nodes in their original order. Because the complete range, anchor, document, and cycle checks have already passed and the anchor is outside the range, each insertion call's preconditions remain true. Keep all rejection checks before the first call, so any `false` return still leaves topology untouched.
6. **Return true.** Each insertion performs constant link work, so the move itself is O(R), in addition to O(R + D) validation/cycle checking. Total time is O(R + D), with O(1) auxiliary space and no allocation. No partial mutations occur on rejection.

### Important same-parent position semantics

`afterThis` is evaluated against the original valid destination child list, but must be outside the moved range. After detaching, insert immediately after that same anchor in the remaining list. For front insertion, use the resulting front. This gives intuitive deterministic reordering, e.g. `[A,B,C,D,E]`, splice `[B,C]` after `D` => `[A,D,B,C,E]`; splice `[D,E]` to front => `[D,E,A,B,C]`. A range that is already at the destination is a successful no-op. The source and destination may be identical; no temporary detached state may escape the method.

## Acceptance tests in `xmltest.cpp`

Use sibling names plus pointer identity and bidirectional link assertions, not only serialized XML. Add a dedicated splice test block near the existing “Insertion with Removal” tests (around lines 2103–2175). Build fresh documents for independent cases.

### Valid operations

1. **Cross-parent, front, multi-node range:** source children `[A,B,C,D]`, destination `[X,Y]`; splice `[B,C]` with null anchor. Expect source `[A,D]`, destination `[B,C,X,Y]`. Assert every moved pointer is the exact original object; `Parent`, `PreviousSibling`, `NextSibling`, `FirstChild`, and `LastChild` are correct at all affected boundaries.
2. **Cross-parent, after anchor and destination tail:** move `[B,C]` after `X` into `[X,Y]`; expect `[X,B,C,Y]`. Repeat with anchor `Y` and verify `_lastChild` semantics via public accessors.
3. **Empty destination and singleton:** move one node to front of empty parent; it must become both first and last child. Also move a singleton to the front of a nonempty destination.
4. **Same-parent forward reorder:** `[A,B,C,D,E]`, splice `[B,C]` after `D`; expect `[A,D,B,C,E]` and valid links in both directions.
5. **Same-parent backward/front reorder:** `[A,B,C,D,E]`, splice `[D,E]` to front; expect `[D,E,A,B,C]`. Also splice `[C,D]` after `A`; expect `[A,C,D,B,E]`.
6. **Same-parent no-ops:** current front range to null anchor and a range already directly after an external anchor both return true and preserve the exact complete sibling topology.
7. **Nested content and lifetime:** move a subtree containing descendants, text/comment nodes, and user data; verify descendants and user data remain accessible, pointer identities survive, serialization remains valid, and `XMLDocument::Clear()`/destruction does not double-delete or leak the moved subtree. Existing same-document ownership and pool/lifetime rules remain in effect.
8. **Serialization:** for representative cross-parent and same-parent moves, run `XMLPrinter`/`Accept` and compare against expected compact XML; assert `Accept` succeeds. This complements pointer/link checks.

### Rejections and transactional guarantee

For each rejection, snapshot both involved trees' ordered child pointers and every node's parent/prev/next plus first/last endpoints; after `false`, compare the complete snapshots and serialization.

1. `first == 0`, `last == 0`, both null, and an endpoint not belonging to the receiver's document.
2. Endpoints with different source parents.
3. Reversed/non-forward endpoint order and an endpoint not reachable from `first`.
4. A non-null anchor from another document, a non-child of the destination, or a child of the source but not destination.
5. Anchor equal to `first`, inside the range, or equal to an interior moved node.
6. Cycle attempts: move a node into itself; move an ancestor into its descendant; move an ancestor/range containing the destination below itself. Confirm rejection and unchanged topology.
7. A destination that is a moved node or one of its descendants, including when the range contains multiple siblings and the receiver is under a nested descendant. Include a deep destination under a moved node near the end of a long range, and a deep destination under a non-moved sibling, to distinguish the cycle decision from merely rejecting deep or long inputs. The implementation's cycle walk should traverse the receiver ancestry once and perform at most one range-membership scan; it must not repeat the ancestry walk for every moved sibling. If this check is factored for focused instrumentation, assert the structural visit bound (at most D ancestor links plus R range links), not an elapsed-time threshold; otherwise keep it as a reviewable loop invariant and retain the behavioral cases.

Use separate `XMLDocument` instances for foreign-document cases. Do not call existing insertion methods with foreign pointers as a test shortcut: those methods assert in debug builds. For this API, the expected path is `false`, not an assertion.

## Compatibility and review

- Do not modify `InsertChildPreamble`, `Unlink`, `DeleteChild`, or existing insertion semantics merely to implement the range splice.
- Keep node `_document`, node type/content, descendants, attributes, and document pool allocation unchanged; only sibling/parent topology changes.
- Ensure the header declaration is exported consistently with the class API and compiles under the project's supported C++ modes. Avoid adding dependencies or changing ABI-relevant data members.
- Run the full existing `xmltest` and CTest suite, then the new focused tests in debug and release builds. Compile a small external-style caller using the public declaration. Run sanitizer-enabled tests if available to catch broken sibling links, destruction mistakes, or traversal loops.
- Review every success path for `_firstChild`/`_lastChild` consistency and every rejection path for zero writes. Add assertions only for internal invariants after validation, not for user-invalid arguments.

## Evidence available now

Plan is based on the owner brief and the pinned repository source above, specifically `tinyxml2.h`'s `XMLNode` API and topology fields; `tinyxml2.cpp`'s `Unlink`, `DeleteChild`, insertion methods, `InsertChildPreamble`, `MarkInUse`, and `XMLDocument::Clear`; and `xmltest.cpp`'s existing same-document move coverage. This is a plan only; no implementation or test execution is claimed.

## Resource bound and rejected alternative

The live operation has no buffering or asynchronous queue: it validates a sibling range, checks ancestry, then relinks each node through existing insertion primitives. Let R be the number of moved siblings and D the receiver's ancestor depth. Range reachability/anchor checks and the actual sequence of insertions each cost O(R); a single receiver-ancestry walk costs O(D). The initial per-moved-node ancestry proposal would instead repeat D work R times (O(R × D)) without adding information: every candidate moved node is a direct child of the same source parent, so at most one node on the receiver's ancestor chain can be such a candidate. The selected O(R + D), O(1)-space check preserves the same cycle guarantee without a cache, allocation, or altered insertion behavior. For practical evidence, include the long-range/deep-destination cases above and verify the source has one ancestry loop and no ancestry loop nested in the range loop; do not claim a wall-clock benefit without measurements. There is no separate runtime budget in the brief, so the acceptance target is the structural bound rather than an invented latency limit.
