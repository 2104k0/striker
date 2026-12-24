# Focused closure receipt

- Target: Q2 answer, Algorithm step 3 and acceptance test 4.
- Observed source: `src/api.c`, `yaml_document_get_root_node()` returns the first active node; `yaml_document_append_sequence_item()` validates existing positive sequence/item IDs and stores the item ID, permitting root ID 1 as its own child. `src/yaml_private.h` defines the active stack bounds and direct `PUSH` operation.
- Before: The algorithm said to initialize marks and seed the worklist with root ID 1; the later mark-on-enqueue instruction was phrased for each valid child. The root mark and exact ID-to-mark offset were not explicit.
- After: Allocate exactly N zeroed marks indexed by validated ID minus one, and mark root offset zero before enqueue just like any child. Add an exact one-node self-loop fixture with success, count 1, one pop, and one edge inspection.
- Discriminating expected result: Construct a root sequence (ID 1) and append ID 1 to itself. Initial mark zero is set before queue insertion; the only popped node counts once, the self-edge finds it marked, and output commits 1. Seeding the root without marking it allows a second pop. The expected result is derived from source and the plan; no implementation or tests were executed.
- Scope: Only Q2 scratch answer, journal, and this receipt changed. Original U2 untouched. The full requested contract was checked against the revised plan; no additional defect was asserted.
