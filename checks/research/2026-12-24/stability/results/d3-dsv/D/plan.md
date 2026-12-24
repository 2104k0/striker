# Plan: lazy chunked DSV row parsing

## Goal and compatibility contract

Add an opt-in synchronous row iterator, `dsvFormat(delimiter).parseRowsChunks(chunks, row?)`, and export `csvParseRowsChunks` and `tsvParseRowsChunks`. Keep existing APIs unchanged.

For every finite iterable of strings, fully consuming the new iterator must produce exactly the same rows as `parseRows(chunks.join(""))`, including the existing parser’s permissive handling of malformed quotes. Invoke `row` only as rows are consumed, with the same zero-based indexing and `null`/`undefined` filtering as `parseRows`.

The implementation must not join the full input, buffer all rows, or replay chunks. It must preserve parsing state across arbitrary chunk boundaries, including quotes, escaped quotes, CRLF, and final empty fields. Early consumer exit and callback or input errors must close the input iterator. Avoid pulling future chunks when the next row can already be yielded. Parsing should be linear in input length, with memory bounded by the current record and currently consumed chunks.

## Source-backed implementation plan

1. **Add a separate chunk parser in `src/dsv.js`.** Keep `parseRows` intact and expose the new method from the object returned by `dsvFormat`. Reuse its delimiter code and the existing `QUOTE`, `NEWLINE`, and `RETURN` character constants. Do not route the new API through `chunks.join("")` or alter parsing behavior of existing methods.

2. **Use an incremental character source over the iterable.** Acquire the synchronous iterator once and read strings as needed. Track the current chunk and offset, plus only the small amount of lookahead needed for parser decisions. Empty chunks must have no effect. Advance to another chunk only when the current one is exhausted and more input is required.

3. **Mirror the existing `parseRows` tokenization rules.** Maintain field, row, end-of-line, and end-of-input state across chunks. Preserve the source parser’s special quoted-field scan and unescaping of doubled quotes, its CR/LF handling, and its behavior when a quote is malformed. Avoid substituting a stricter CSV state machine: that could reject or reinterpret inputs which the current parser accepts.

4. **Preserve end-of-input behavior without joining.** The current parser removes one terminal LF and then one immediately preceding CR before tokenization. Account for that terminal suffix incrementally, including when it spans chunk boundaries, so it is not misread as an extra row terminator. Keep the pending suffix bounded rather than retaining earlier input. Ensure separator-at-EOF still produces a final empty field, while empty input produces no rows.

5. **Yield rows on demand.** Parse only far enough to produce the next row. If `row` is provided, call it once for that row with the current index, then advance the index even when its return value filters the row out. Continue parsing on the next iterator pull, rather than eagerly parsing later rows. This preserves laziness and ensures callback side effects occur only as the consumer advances.

6. **Close the source iterator on termination.** Implement cleanup so consumer `return()`/early loop exit and exceptions from `row` or `chunks.next()` trigger the source iterator’s `return()` when available. Preserve and propagate the original callback or input error. Normal exhaustion should finish without an unnecessary extra pull after completion.

7. **Wire public exports.** Add `csvParseRowsChunks` and `tsvParseRowsChunks` in `src/csv.js` and `src/tsv.js`, respectively, and re-export them from `src/index.js`, following the existing named-export pattern.

## Acceptance tests

Add tests alongside the existing parser tests, using the existing `dsvFormat`, `csvParseRows`, and `tsvParseRows` APIs as compatibility oracles.

- **Parity:** For representative CSV, TSV, and custom-delimiter inputs, compare full iterator output against `parseRows(chunks.join(""))`. Include empty input, empty chunks, quoted delimiters, quoted newlines, doubled quotes, bare CR, LF, CRLF, terminal separators, and trailing newline combinations.
- **Every split boundary:** For each representative string, split it at every character boundary, including splits inside CRLF, quotes, doubled quotes, and delimiters; also include empty chunks between pieces. Confirm identical rows for each partition.
- **Malformed quotes:** Include unmatched and otherwise malformed quoted fields and assert exact parity with the existing parser rather than a stricter interpretation.
- **Callback contract:** Verify callback order and indexes; verify filtered rows still consume an index; verify `null` and `undefined` filter results; and confirm callbacks are not invoked for later rows until the iterator is advanced.
- **Early exit and cleanup:** Use an instrumented iterable to confirm that stopping after a yielded row calls its `return()` and does not pull later chunks unnecessarily.
- **Errors:** Verify a callback exception propagates and closes the source; verify an exception thrown by the source propagates without silently changing output or continuing iteration.
- **Exports and regressions:** Test the new CSV and TSV named exports. Run the existing test suite and lint checks to confirm legacy APIs remain unchanged.
- **Resource behavior:** Exercise many chunks and many rows while consuming incrementally. Confirm the implementation does not join or retain the entire input or accumulate all output rows; assess the parser’s dominant work as linear in characters consumed.

## Completion check

Before delivery, verify the new methods and named exports are present, run the focused parity/laziness/cleanup tests and the existing suite, and confirm the final change does not modify existing API behavior.
