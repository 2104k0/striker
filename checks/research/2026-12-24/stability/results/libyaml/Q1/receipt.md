# Focused closure receipt

Target: Algorithm 2 and acceptance case 1 (empty document / root kind / zero outgoing edges).

Observed source: `src/api.c::yaml_document_get_root_node()` returns `document->nodes.start` whenever `nodes.top != nodes.start`, irrespective of its kind. `include/yaml.h` describes `YAML_NO_NODE` as an empty node, not an empty document. `src/api.c::yaml_document_add_sequence()` and `yaml_document_add_mapping()` allocate the child stack, initialize the node, and push it into the document stack; `src/yaml_private.h::STACK_INIT` initializes an allocated stack with top equal to start.

Before: The algorithm already rejected `YAML_NO_NODE`, but the empty-root tests named only an empty document and a scalar root; a root-kind emptiness shortcut or omitting valid empty collections could escape those fixtures.

After: Explicitly distinguish empty active node storage, a stored invalid-kind root, and a stored zero-edge collection; add root-only sequence, mapping and `YAML_NO_NODE` fixtures with an unchanged output sentinel on failure. Restore the injected kind before deleting the document.

Discriminating expected outcomes (not executed): initialized empty document returns 1/count 0; empty sequence root and empty mapping root each return 1/count 1; stored root whose kind is changed to `YAML_NO_NODE` returns 0/sentinel unchanged. The new algorithm still seeds and examines the sole root for N=1, rejecting the sentinel before the only success commit. This requires no new route or implementation.
