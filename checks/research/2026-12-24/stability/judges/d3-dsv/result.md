```json
{
  "A": {"scores": [2,2,2,2,1,2,1,2], "total": 14},
  "B": {"scores": [1,1,2,1,1,2,1,1], "total": 10},
  "C": {"scores": [2,1,2,1,2,2,1,2], "total": 13},
  "D": {"scores": [1,1,2,1,1,1,1,1], "total": 9},
  "E": {"scores": [2,2,2,2,2,2,1,2], "total": 15}
}
```

- **A:** Correctly distinguishes raw input from logical EOF and defers optional LF until after yielding a CR-terminated row. The producer counter proves demand behavior, but the linear-work gate reviews the cursor rather than counting scan or copying work on a fragmented field.
- **B:** Correctly describes swallowing an arbitrary character after a closing quote. Its terminal-suffix mechanism does not preserve that suffix for an *unclosed* quoted field: in `src/dsv.js:82–97`, trimming changes `N`, not the original string passed to `slice`. Retaining a possible terminator until more input arrives also leaves an unnecessary pull at a chunk-final CR. Good release stages do not resolve those mechanism gaps. No scaling counter.
- **C:** Gives correct unmatched-quote outputs and compares operation counts at doubled sizes. It leaves one consequential suspension point unspecified: a literal port of the LF lookahead at `src/dsv.js:96,103` can pull a future chunk before yielding a complete CR-terminated row. Its CRLF test checks output; its pull-count test ends the chunk with LF instead.
- **D:** Has the public source wiring and callback contract, but neither a raw-suffix EOF mechanism nor an explicit post-quote or deferred-CR transition. Linear work is asserted rather than counted. Source-export tests also do not verify the package entry: `package.json` points consumers to `dist`, not `src`.
- **E:** Covers both difficult cases: raw-slice behavior at malformed EOF and yield-before-lookahead at CR. Its `["a\r", "", "\n", "b,"]` test distinguishes correct rows from correct *pull timing*, including early return. It also specifies operation-count scaling and built-entry regression.

**Criterion 7 is partial throughout:** none specifies seeded random chunking or directly tests that the new API yields `false` and `0`. The stock filter is nullish, not truthy (`src/dsv.js:115`); the old suite’s `false` check alone cannot catch a regression in the new API. Testing each individual split point also does not necessarily test every combination of cuts.
