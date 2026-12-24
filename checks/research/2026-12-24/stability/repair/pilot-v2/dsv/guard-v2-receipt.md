# Regression guard v2 receipt

## Decision
No-op. The plan already handles the consequential distinctions challenged by the guard; no justified correction was found.

## Source evidence reviewed
- `source/src/dsv.js`: `parseRows` decrements its logical `N` for terminal LF and then preceding CR, while retaining and slicing the raw `text`. Its quoted-token loop can run beyond `N`; the resulting raw slice can include the first stripped suffix code unit. The plan preserves this distinction and gives exact unmatched-quote witnesses for LF and CRLF.
- `source/src/dsv.js`: quoted fields consume one code unit after the closing quote, with only CR/LF treated as row termination; CR consumes a following LF. The plan preserves this permissive post-quote rule rather than imposing stricter CSV validation.
- `source/src/csv.js`, `source/src/tsv.js`, `source/src/index.js`: named exports are direct aliases/re-exports, matching the plan's additive export path.
- The plan's split-partition parity, malformed quote, callback-demand, cleanup, and build-entry acceptance gates retain the unchanged `parseRows` oracle and include compound terminal-CR/LF cases.

## Before / after
- Before: supplied `answer.md` already specifies raw-input versus logical-limit handling, source-compatible post-quote consumption, demand-driven pulls, close/error behavior, and discriminating acceptance tests.
- After: no plan change.

## Discriminating expected results
- Against pinned `parseRows`, all partitions of `"abc\n` should yield `[["abc\n"]]`; all partitions of `"abc\r\n` should yield `[["abc\r"]]`.
- `[]`, `["\n"]`, and `["\r", "\n"]` should match oracle outputs `[]`, `[[""]]`, and `[[""]]`.
- Compound suffix cases `a,b\r\n` split before LF and `a,b\r\n\r` split across the final CR should match the oracle for every partition; this distinguishes suffix retention from global trimming and checks the next legal row transition.
- A quoted first row must be yielded and callback-invoked before a later-row chunk is pulled; after early return, the source iterator's `return()` is called once and that later chunk remains unpulled.

## Observation status
Plan-only review. These are expected test outcomes, not executed or observed results. No implementation or tests were run.
