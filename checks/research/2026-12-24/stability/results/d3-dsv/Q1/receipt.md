# Focused-closure receipt

**Target:** d3-dsv Q1, terminal suffix handling in step 4 and malformed-quote parity; U1 left untouched.

**Observed source:** `src/dsv.js:73–115`. `eof` uses the raw input length before `N` is reduced. Lines 83–84 reduce only `N`. The quoted-field scan at line 93 increments `I` while reading raw `text.charCodeAt`; the return at line 97 slices raw `text` through `i - 1`. Existing `test/csv-test.js:183–195` explicitly distinguishes raw empty input from LF, CR and CRLF-only input.

**Before:** The core plan called for withholding an unresolved terminal suffix without distinguishing raw storage from the logical scanning limit. A globally trimming adapter could lose raw characters used by the malformed quote branch and unnecessarily pull the next chunk before yielding a finalizable row.

**After:** The revised step 4 specifies two-code-unit pending suffix only in the unresolved quote branch, explicit raw-versus-logical cursor boundary at malformed EOF, immediate recognition of a known unquoted row terminator, deferred LF-after-CR handling, no synthetic empty record after a physical terminator, and raw empty-input distinction. Goal contract and parity tests are aligned.

**Discriminating expected result (derived, not executed):** For raw `"abc\r\n`, length=6 and N=4, the loop finishes with I=6 and raw slice(1,5) retains CR: `[["abc\r"]]`. For raw `"abc\n`, length=5 and N=4, raw slice(1,5) retains LF: `[["abc\n"]]`. A globally trimmed adapter instead returns `[["abc"]]` in both cases. Splits across every character, including CR/LF boundaries, must match the pinned result. The preserved demand fixture still yields its first complete record before pulling chunk three.

No project code modified or run.
