# Focused closure receipt

Target: Step 3 and early-exit acceptance check: a CR at the end of a chunk.

Observed source: `src/dsv.js`, `parseRows.token()`, both the quoted and unquoted branches set `eol = true` on CR and consume a following LF if present. The old implementation reads the contiguous string; a direct streaming port that peeks across chunks at CR would unnecessarily pull a future chunk before yielding a finished record. A port that yields on CR without retaining the LF-suppression state could instead create an extra empty row on resume.

Before: The plan instructed the implementer to carry line-ending state and yield complete rows without specifying when CRLF lookahead must occur. Its first-yield test used LF rather than CR, so eager CR lookahead could pass.

After: A record-ending CR sets a pending-CR flag; yield/callback first, then on resume skip one following LF (over empty chunks), leave any non-LF untouched, and do not invent a row at EOF after a record ending. The acceptance check observes both pull count and row/callback sequence.

Discriminating case (derived from source; not executed): `["a\r", "", "\n", "b,"]` must yield `["a"]` on the first `next()` with one source pull, then `["b", ""]` on resume, followed by completion. Early return after the first row closes the source once without pulling the remaining chunks. The old parser gives the same two rows for the concatenated string.
