# Engineering plan: reachable-node count API

## Goal and contract

Add the public function

`int yaml_document_get_reachable_node_count(const yaml_document_t *document, size_t *count)`

to count distinct nodes reachable from the document root. The root is the first node in `document->nodes`, consistent with `yaml_document_get_root_node()`. A scalar has no outgoing edges; a sequence has one edge per item; a mapping has two edges per pair, key and value. Node IDs are the existing 1-based integer indices used in sequence items and mapping pairs. A node reached through multiple aliases/edges is counted once. Cycles terminate. Nodes not reachable from the root, including their malformed references, are ignored.

Return 1 and assign the count on success, including an initialized empty document (count 0). Return 0 for either null argument, any invalid reachable child index or reachable node kind, allocation failure, or arithmetic overflow. On every failure, do not write through a non-null `count`. Do not modify the document. Do not recurse on the C stack. Preserve the existing public structures and behavior.

## Source fit and API placement

The pinned source stores document nodes contiguously in `yaml_document_t.nodes.start/top/end`; the first node is the root, and `yaml_document_get_node()` resolves a positive 1-based index. Sequence edges are in `node.data.sequence.items.start..top`; mapping edges are in `node.data.mapping.pairs.start..top`. The node enum has scalar, sequence, and mapping kinds, plus `YAML_NO_NODE`. Existing document API declarations are grouped in `include/yaml.h`, with implementations in `src/api.c`; the library source list already compiles that file. Keep the addition to the function declaration, implementation, API docs, and tests: no struct layout or existing function changes.

Declare the function with `YAML_DECLARE(int)` beside the document accessors. Document the root, traversal, distinct-node semantics, empty-document behavior, failure/output guarantee, and lack of document mutation. Implement it in `src/api.c` using the existing public node layout directly, not the mutable `yaml_document_get_node()` helper.

## Algorithm

1. Validate both arguments before doing work. Derive the number of stored nodes from the initialized document’s node-stack bounds, treating an empty stack as zero. Check all size conversions and multiplication/addition needed for temporary storage before allocating. Follow the repository’s allocator conventions.
2. For an empty node stack, set `*count = 0` and return success without allocation.
3. For nonempty storage, allocate a visited mark array indexed by node ID and an explicit worklist of node IDs. The worklist can be bounded to at most the number of stored nodes because a node is enqueued only the first time it is marked. Check allocation-size arithmetic and every allocation result. Initialize the visited marks and seed the worklist with root ID 1.
4. Pop an ID, validate it is in range before converting to an array offset or accessing a node, then inspect its type. Count it once (with a `SIZE_MAX` guard). Scalars add no edges. For sequences, validate each item ID before enqueueing. For mappings, validate both key and value IDs for each pair before enqueueing. Reject unknown kinds, including `YAML_NO_NODE`, only if the corresponding node is reachable.
5. For each valid child, if not yet visited, mark it and enqueue it. Mark-on-enqueue prevents duplicate work through aliases, repeated edges, and cycles. Iterate only the active ranges ending at `top`; do not inspect spare capacity or unrelated document nodes.
6. On success, release temporary storage, then assign the locally accumulated count to `*count` and return 1. On every failure path, release all temporary allocations and return 0 without assigning `*count`. This delayed commit is essential to the output-unchanged guarantee.

Use bounds checks that avoid signed overflow and unsafe pointer arithmetic: reject IDs below 1 or above the computed node count before indexing. Guard count increments and the storage-size calculations explicitly even where a valid in-memory document makes overflow unlikely. Do not use recursion, global state, or mutate node data. Time is O(N + E) for N stored nodes and E edges in reachable sequence/mapping entries; auxiliary memory is O(N). Each reachable node and its active outgoing edges are processed once.

## Acceptance tests

Add focused C tests in a document API test executable (for example `tests/test-document.c`) and register it in both `tests/CMakeLists.txt` and `tests/Makefile.am` alongside the existing test programs. Use public document initialization/add/append APIs for ordinary graphs. For malformed reachable/unreachable reference cases, construct a valid initialized document and deliberately alter only the relevant node item/pair field; restore or delete safely without passing malformed structures to unrelated traversals.

1. **Empty and scalar roots:** initialized empty document succeeds with zero; one scalar root succeeds with one. Also exercise null document, null output, and both null; each fails and a sentinel output remains unchanged where non-null.
2. **Tree edges:** root sequence with scalar and nested sequence children; expected count includes root and every unique descendant. Root mapping must count each key and each value, including collection-valued keys/values.
3. **Shared nodes / aliases:** append the same child ID multiple times in one sequence and across parents; mapping key/value or distinct pairs may reference the same node. Expected count includes it once.
4. **Cycle termination:** create a sequence that references itself and a two-node cycle (and, if practical, a mapping/sequence mixed cycle). Each call terminates and returns the number of distinct reachable nodes.
5. **Unreachable storage:** append a valid root and later unused nodes; verify they are excluded. Put an invalid child index or invalid node kind only in an unreachable node and verify the call still succeeds with the root’s reachable count.
6. **Reachable invalid data:** separately inject an out-of-range sequence item, invalid mapping key, invalid mapping value, and reachable invalid node kind. Each returns 0 and preserves a distinctive sentinel `*count`. Include nonpositive IDs where representable.
7. **Allocation and overflow paths:** exercise temporary-allocation failure with the project’s available allocator/linker fault-injection technique (or a narrowly scoped test wrapper if none exists), verifying cleanup and unchanged output. Exercise checked-size/overflow branches through a testable internal size-calculation seam or boundary test without fabricating invalid pointer ranges. Confirm no leak on partial allocation failure. Avoid adding production API solely to expose a test hook.
8. **Deep nesting and bounded work:** build a long chain of nested sequence nodes (deep enough to exceed ordinary recursive stack limits) and verify success without stack overflow. Build a high-fanout graph with many repeated references and a cycle; verify the result is distinct-node count and does not scale with the number of alias paths.
9. **Non-mutation:** snapshot relevant document node metadata and edge arrays before a successful call and compare afterward; repeat for failures. The function must leave nodes, root, storage bounds, and all edges unchanged.

Run the new test directly and through the project’s CMake/CTest and Autotools `make check` configurations. Run the existing test suite unchanged. Build the public library and compile/link a small client that includes `yaml.h` and calls the new symbol, checking exported symbol visibility on supported shared-library builds. Run with available address/undefined-behavior sanitizers where supported, especially on malformed reachable-index tests.

## Completion criteria

The API documentation and declaration match the implementation’s exact semantics; the new symbol links from an external C client; all focused and existing tests pass under both supported build systems; allocation/error paths preserve the caller’s output and release temporary memory; deep/cyclic/shared graphs terminate with correct counts; unreachable malformed nodes do not cause failure; and no existing ABI layout or behavior is changed.

