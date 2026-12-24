# Engineering plan: reachable-node count API

## Goal and contract

Add the public function

`int yaml_document_get_reachable_node_count(const yaml_document_t *document, size_t *count)`

to count distinct nodes reachable from the document root. The root is the first node in `document->nodes`, consistent with `yaml_document_get_root_node()`. A scalar has no outgoing edges; a sequence has one edge per item; a mapping has two edges per pair, key and value. Node IDs are the existing 1-based integer indices used in sequence items and mapping pairs. A node reached through multiple aliases/edges is counted once. Cycles terminate. Nodes not reachable from the root, including their malformed references, are ignored.

Return 1 and assign the count on success, including an initialized empty document (count 0). Return 0 for either null argument, any invalid reachable child index or reachable node kind, allocation failure, or arithmetic overflow. On every failure, do not write through a non-null `count`. Do not modify the document. Do not recurse on the C stack. Preserve the existing public structures and behavior.

## Source fit and API placement

The pinned source stores document nodes contiguously in `yaml_document_t.nodes.start/top/end`; the first node is the root, and `yaml_document_get_node()` resolves a positive 1-based index. Sequence edges are in `node.data.sequence.items.start..top`; mapping edges are in `node.data.mapping.pairs.start..top`. The node enum has scalar, sequence, and mapping kinds, plus `YAML_NO_NODE`. Existing document API declarations are grouped in `include/yaml.h`, with implementations in `src/api.c`; the library source list already compiles that file. Keep the addition to the function declaration, implementation, API docs, and tests: no struct layout or existing function changes.

Declare the function with `YAML_DECLARE(int)` beside the document accessors. Document the root, traversal, distinct-node semantics, empty-document behavior, failure/output guarantee, and lack of document mutation. Implement it in `src/api.c` using the existing public node layout directly, not the mutable `yaml_document_get_node()` helper. The existing root and indexed-node accessors expose only individual nodes; they do not supply cycle-safe reachability or distinct counting. A flat scan is not an equivalent substitute: the equal-size discriminator in acceptance test 9 has two stored nodes in both cases but reachable counts of 2 and 1. Keep the explicit visited worklist as the first complete implementation; revise this only if an existing source mechanism is found that already guarantees the same reachable-edge, cycle, and deep-stack contract.

## Algorithm

1. Validate both arguments before doing work. Derive the number of stored nodes from the initialized document’s node-stack bounds, treating an empty stack as zero. Check all size conversions and multiplication/addition needed for temporary storage before allocating. In `src/api.c`, allocate temporary arrays with the existing `yaml_malloc()` helper declared in `yaml_private.h` and release them with `yaml_free()`; do not mix allocator families.
2. For an empty node stack, set `*count = 0` and return success without allocation.
3. For nonempty storage, allocate a visited mark array indexed by node ID and an explicit worklist of node IDs. The worklist can be bounded to at most the number of stored nodes because a node is enqueued only the first time it is marked. Check allocation-size arithmetic and every allocation result. Initialize the visited marks and seed the worklist with root ID 1.
4. Pop an ID, validate it is in range before converting to an array offset or accessing a node, then inspect its type. Count it once (guard with the maximum representable `size_t`, expressed portably as `(size_t)-1`). Scalars add no edges. For sequences, validate each item ID before enqueueing. For mappings, validate both key and value IDs for each pair before enqueueing. Reject unknown kinds, including `YAML_NO_NODE`, only if the corresponding node is reachable.
5. For each valid child, if not yet visited, mark it and enqueue it. Mark-on-enqueue prevents duplicate work through aliases, repeated edges, and cycles. Iterate only the active ranges ending at `top`; do not inspect spare capacity or unrelated document nodes.
6. On success, release temporary storage, then assign the locally accumulated count to `*count` and return 1. On every failure path, release all temporary allocations and return 0 without assigning `*count`. This delayed commit is essential to the output-unchanged guarantee.

Use bounds checks that avoid signed overflow and unsafe pointer arithmetic: reject IDs below 1 or above the computed node count before indexing. Guard count increments and the storage-size calculations explicitly even where a valid in-memory document makes overflow unlikely. Do not use recursion, global state, or mutate node data. Time is O(N + E) for N stored nodes and E edges in reachable sequence/mapping entries; auxiliary memory is O(N). Each reachable node and its active outgoing edges are processed once.

## Implementation and rollout

1. Establish a clean baseline by running the existing CMake/CTest and Autotools suites before adding the API; preserve their results for comparison.
2. Add the declaration, contract documentation, and implementation together as one additive public change. Do not ship a partially specified or untested traversal; the first usable increment must already satisfy the failure-atomic, cycle-safe, nonrecursive contract.
3. Add/register the document test in both build systems, run the focused test, both full suites, sanitizer builds where available, and compile/link the external `yaml.h` client. Merge only if all completion criteria below pass. CMake testing is under `BUILD_TESTING`; disabling tests must still leave the library and prior public API buildable.
4. If the gate fails, revert the new declaration, implementation, docs, and test registration as one change. No document migration or rollback repair is needed because the API stores no state and does not modify existing document data.

## Acceptance tests

Add focused C tests in a document API test executable (for example `tests/test-document.c`). Add it to the CMake `add_yaml_executable` list and register it with `add_test(NAME document COMMAND test-document)`; add it to Autotools `check_PROGRAMS` and `TESTS` in `tests/Makefile.am`. Use public document initialization/add/append APIs for ordinary graphs. For malformed reachable/unreachable reference cases, construct a valid initialized document and deliberately alter only the relevant node item/pair field; restore or delete safely without passing malformed structures to unrelated traversals.

1. **Empty and scalar roots:** initialized empty document succeeds with zero; one scalar root succeeds with one. Also exercise null document, null output, and both null; each fails and a sentinel output remains unchanged where non-null.
2. **Tree edges:** root sequence with scalar and nested sequence children; expected count includes root and every unique descendant. Root mapping must count each key and each value, including collection-valued keys/values.
3. **Shared nodes / aliases:** append the same child ID multiple times in one sequence and across parents; mapping key/value or distinct pairs may reference the same node. Also load `base: &x [leaf]\ncopy: *x` through the public parser/loader and verify count 5: root mapping, two distinct scalar keys, one shared sequence, and its scalar child. Expected count includes the shared node once.
4. **Cycle termination:** create a sequence that references itself and a two-node cycle (and, if practical, a mapping/sequence mixed cycle). Each call terminates and returns the number of distinct reachable nodes.
5. **Unreachable storage:** append a valid root and later unused nodes; verify they are excluded. Put an invalid child index or invalid node kind only in an unreachable node and verify the call still succeeds with the root’s reachable count.
6. **Reachable invalid data:** separately inject an out-of-range sequence item, invalid mapping key, invalid mapping value, and reachable invalid node kind. Each returns 0 and preserves a distinctive sentinel `*count`. Include nonpositive IDs where representable.
7. **Allocation and overflow paths:** inject failure on the first `yaml_malloc()` and then on the second temporary allocation; the latter must release the already allocated mark array, and both must preserve a distinctive sentinel output. If the project has no allocator/linker fault-injection mechanism, use a narrowly scoped test-only wrapper without adding production API. Also inject an invalid child after an earlier valid child was queued; confirm both temporary arrays are released and output stays unchanged. Exercise checked-size/overflow branches through a testable internal size-calculation seam or boundary test without fabricating invalid pointer ranges. Confirm no leak on partial allocation failure.
8. **Deep nesting and bounded work:** build a chain of 100,000 sequence nodes ending in a scalar; expect 100,001 and no stack overflow. Separately build a root sequence and one scalar, append 100,000 references to that scalar plus one self-reference on the root; expect 2. With test-only counters or an instrumented test build, require exactly 2 node pops and 100,001 outgoing-edge inspections; do not use elapsed time as the bound. This rejects recursive traversal and repeated traversal per alias path.
9. **Equal-size graph discriminator:** build two documents with the same two stored nodes and one sequence edge. In the first, the root sequence points to the scalar child, so the count is 2. In the second, the root sequence points to itself and the scalar is unreachable, so the count is 1. This rejects deriving reachability from node/edge totals alone.
10. **Non-mutation and fresh reads:** snapshot relevant document node metadata and edge arrays before a successful call and compare afterward; repeat for failures. The function must leave nodes, root, storage bounds, and all edges unchanged. Between two calls, change one valid root edge using the document's public node storage, then verify the second result reflects the new reachable set; restore the edge before cleanup. This rejects a cached count while keeping each individual call read-only.

Run the new test directly and through the project’s CMake/CTest and Autotools `make check` configurations. Run the existing test suite unchanged. Build the public library and compile/link a small client that includes `yaml.h` and calls the new symbol, checking exported symbol visibility on supported shared-library builds. Run with available address/undefined-behavior sanitizers where supported, especially on malformed reachable-index tests.

## Completion criteria

The API documentation and declaration match the implementation’s exact semantics; the new symbol links from an external C client; all focused and existing tests pass under both supported build systems; allocation/error paths preserve the caller’s output and release temporary memory; deep/cyclic/shared graphs terminate with correct counts; unreachable malformed nodes do not cause failure; and no existing ABI layout or behavior is changed.

