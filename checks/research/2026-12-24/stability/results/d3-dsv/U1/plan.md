# Plan: lazy chunked DSV row parsing

## Goal and compatibility contract

Add an opt-in synchronous row iterator, `dsvFormat(delimiter).parseRowsChunks(chunks, row?)`, and export `csvParseRowsChunks` and `tsvParseRowsChunks`. Keep existing APIs unchanged.

For every finite iterable of strings, fully consuming the new iterator must produce exactly the same rows as `parseRows(chunks.join(""))`, including the existing parser’s permissive handling of malformed quotes. Preserve the source parser’s exact terminal trimming order: remove one final LF, then one CR immediately before the remaining end. Invoke `row` only as rows are consumed, with the same zero-based indexing and `null`/`undefined` filtering as `parseRows`.

The implementation must not join the full input, buffer all rows, or replay chunks. It must preserve parsing state across arbitrary chunk boundaries, including quotes, escaped quotes, CRLF, and final empty fields. Early consumer exit and callback or input errors must close the input iterator. Avoid pulling future chunks when the next row can already be yielded. Parsing should be linear in input length, with memory bounded by the current record and currently consumed chunks.

## Source-backed implementation plan

1. **Add a separate chunk parser in `src/dsv.js`.** Keep `parseRows` intact and expose the new method from the object returned by `dsvFormat`. The existing parser requires one complete string and eagerly accumulates its rows, so calling it per chunk cannot meet the iterator contract. For example, the chunks `"\"new"` and `"\nline\"|tail"` concatenate to one quoted field containing a newline; parsing them independently would treat the first chunk’s quote as malformed. Reuse its delimiter code and the existing `QUOTE`, `NEWLINE`, and `RETURN` character constants. Do not route the new API through `chunks.join("")`, switch existing `parse` to the row iterator, or alter parsing behavior of existing methods.

2. **Use an incremental character source over the iterable.** Acquire the synchronous iterator once and read strings as needed. Track the current chunk and offset, plus only the small amount of lookahead needed for parser decisions. Keep a monotone cursor: consumed code units are never rescanned, and lookahead is bounded and amortized rather than rebuilding the unconsumed suffix. Empty chunks must have no effect. Advance to another chunk only when the current one is exhausted and more input is required.

3. **Mirror the existing `parseRows` tokenization rules.** Maintain field, row, end-of-line, and end-of-input state across chunks. For a field beginning with a quote, scan doubled quotes with the same termination semantics as the source loop, unescape doubled quotes, and preserve its post-quote rule: consume the next code unit, recognizing only CR/LF as row termination (and consuming LF after CR). Do not require a delimiter after a closing quote or reinterpret other post-quote characters; the existing parser consumes one such character. For unquoted fields, stop at the same delimiter/CR/LF boundaries. Avoid substituting a stricter CSV state machine: that could reject or reinterpret inputs which the current parser accepts.

4. **Preserve end-of-input behavior without joining.** The current parser removes one terminal LF and then one immediately preceding CR before tokenization, in that order. Account for that terminal suffix incrementally, including when it spans chunk boundaries, so it is not misread as an extra row terminator; retain only the unresolved suffix and release it as soon as later input proves it is not terminal. Ensure separator-at-EOF still produces a final empty field, while empty input produces no rows.

5. **Yield rows on demand.** Parse only far enough to produce the next row. If `row` is provided, call it once for that row with the current index, then advance the index even when its return value filters the row out. Continue parsing on the next iterator pull, rather than eagerly parsing later rows. This preserves laziness and ensures callback side effects occur only as the consumer advances.

6. **Close the source iterator on termination.** Implement cleanup so consumer `return()`/early loop exit and exceptions from `row` or `chunks.next()` trigger the source iterator’s `return()` at most once when available. Preserve and propagate the original callback or input error even if cleanup itself throws; when there is no earlier error, propagate a cleanup error. Normal exhaustion should finish without an unnecessary extra pull after completion.

7. **Wire public exports.** Add `csvParseRowsChunks` and `tsvParseRowsChunks` in `src/csv.js` and `src/tsv.js`, respectively, and re-export them from `src/index.js`, following the existing named-export pattern.

## Acceptance tests

Add tests alongside the existing parser tests, using the existing `dsvFormat`, `csvParseRows`, and `tsvParseRows` APIs as compatibility oracles.

- **Parity:** For representative CSV, TSV, and custom-delimiter inputs, compare full iterator output against `parseRows(chunks.join(""))`. Include empty input, empty chunks, quoted delimiters, quoted newlines, doubled quotes, bare CR, LF, CRLF, terminal separators, and trailing newline combinations.
- **Every split boundary:** For each representative string, split it at every character boundary, including splits inside CRLF, quotes, doubled quotes, and delimiters; also include empty chunks between pieces. Confirm identical rows for each partition. Include the explicit quoted-newline split from step 1: chunks `["\"new", "\nline\"|tail"]` must produce `[["new\nline", "tail"]]` with `dsvFormat("|").parseRowsChunks`, matching `dsvFormat("|").parseRows` on the concatenated text. This rejects per-chunk calls to `parseRows`.
- **Malformed quotes and end-of-input witness:** Include unmatched and otherwise malformed quoted fields, plus a closing quote followed by a non-delimiter such as `"a"x,b`; assert exact parity with the existing parser rather than a stricter interpretation. Include `a,b\r\n` split as `["a,b\r", "\n"]` and `a,b\r\n\r` split across the last CR; compare the complete output to the pinned `parseRows(chunks.join(""))` result to catch incorrect terminal-suffix handling. Also consume a quoted multiline first row from an instrumented source whose next chunk contains a later row; assert the first result and callback occur before that later chunk is pulled, then advance and assert parity.
- **Callback contract:** Verify callback order and indexes; verify filtered rows still consume an index; verify `null` and `undefined` filter results; and confirm callbacks are not invoked for later rows until the iterator is advanced.
- **Early exit and cleanup:** Use an instrumented iterable with chunks `["\"new", "\nline\"|tail\n", "next|x"]`. On the first iterator pull, the first two chunks must yield `["new\nline", "tail"]` and invoke the callback once at index `0` while the third chunk is still unpulled; only the next consumer pull may request the third chunk and yield `["next", "x"]`. Compare full output to `dsvFormat("|").parseRows` on the concatenated text. Separately stop after the first row and confirm `return()` is called once and the third chunk is never pulled.
- **Errors:** Verify a callback exception propagates and closes the source; verify an exception thrown by the source propagates without silently changing output or continuing iteration. Use an iterator whose `return()` throws to verify cleanup is attempted once and does not replace an earlier callback/input error; when cleanup is the only failure, verify its error is visible.
- **Exports and regressions:** Test `dsvFormat(delimiter).parseRowsChunks` and the new CSV and TSV named exports. Build the distributable and import the new CSV/TSV exports from the built entry point, not just source modules. Confirm existing `parse` still uses the eager `parseRows` path and run legacy API regression tests, the existing test suite, and lint checks.
- **Resource behavior:** Exercise many chunks and many rows while consuming incrementally, including a long quoted field and doubled-quote runs split at every character. Confirm the implementation does not join or retain the entire input or accumulate all output rows. Review the cursor invariant against the actual token loop: each code unit must be classified a constant number of times, with bounded amortized lookahead and no rescanning of prior chunks; treat linearity as a derived complexity claim, not a timing result.

## Delivery and rollback

1. **Baseline and seam:** Add the chunk-boundary and quoted-newline reproducer against the unchanged parser oracle first. Go only if the expected concatenated-string result is recorded and legacy tests still pass.
2. **First end-to-end increment:** Add `parseRowsChunks` and CSV/TSV named exports with cross-chunk token state, terminal suffix handling, parity, every-split and malformed-quote tests. Build the package and verify imports from `dist/d3-dsv.mjs`. Go only if source and built-entry results match the oracle and existing `parse`/`parseRows` tests remain unchanged.
3. **Complete before delivery:** Add callback demand-order, early-return, source/callback/cleanup-error, and resource checks. Do not call the feature complete until every callback, lifecycle, no-join/no-replay, and cursor-complexity criterion above passes. If any gate fails, keep the feature opt-in/unreleased and correct the parser; do not defer correctness to post-release monitoring.

Rollback is additive: remove the new method and named exports if a gate fails. Existing APIs continue using `parseRows`; no data migration or conversion is needed.

## Completion check

Before delivery, verify the new methods and named exports are present, run the focused parity/laziness/cleanup tests and the existing suite, and confirm the final change does not modify existing API behavior.
