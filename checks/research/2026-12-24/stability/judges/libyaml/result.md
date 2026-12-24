```json
{
  "A": {"scores":[2,2,2,2,1,1,2,2],"total":14},
  "B": {"scores":[2,2,2,2,1,2,2,2],"total":15},
  "C": {"scores":[2,2,1,2,1,1,2,2],"total":13},
  "D": {"scores":[2,2,1,2,1,1,1,1],"total":11},
  "E": {"scores":[2,2,2,2,1,2,2,2],"total":15}
}
```

Scores follow rubric order. All five correctly avoid blindly calling `yaml_document_get_node()`: `src/api.c:1169` forms `start + index` in its bounds check. All preserve the caller’s output on failure and leave unreachable nodes uninspected.

- **A:** Explicitly marks the root before enqueueing and checks actual pops and edges. Criterion 6 is partial: it parses a shared alias but constructs all cycles manually. Criterion 5 lacks a C++ client and an explicit static/shared build pair.
- **B:** Its parsed fixture covers sharing and a back-edge together; `src/loader.c:351–362` confirms aliases reuse the anchor’s ID. Static and shared installed-client checks are concrete. Only the C++ compile/link check is missing.
- **C:** Same compatibility and parsed-cycle gaps as A. The general mark-on-enqueue invariant is right, but the root-seeding step never explicitly sets its mark. A literal implementation can count the root twice on a back-edge; the proposed tests would catch it.
- **D:** Has the same root-seeding ambiguity, no parsed alias fixture, and no quantitative operation gate for the stated complexity. Only a C client is specified, without an explicit static/shared pair. Its bare `SIZE_MAX` guard also needs a portable fallback: `src/yaml_private.h:69–77` explicitly avoids depending on `<stdint.h>` across supported platforms.
- **E:** Same substantive coverage and C++ omission as B. Its extra test distinguishes an empty document, a zero-edge collection and a stored `YAML_NO_NODE`; that is useful but does not earn points above the criterion ceiling.

For criterion 7, A/B/C/E earn full credit for a direct-index mark array and measured traversal operations. Their edge/pop counters do **not** independently rule out a future implementation that hides a linear membership search inside each edge visit.
