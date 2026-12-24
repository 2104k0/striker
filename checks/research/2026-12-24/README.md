# Striker research update — 2026-12-24

The current release retains the complete repository route and its existing cards. It strengthens their distinct evidence obligations and acceptance handoff; the resource card explicitly challenges unnecessary dominant work. It also provides an in-context chat fallback without a required second model or script. Experimental route selection is documented below, not enabled by default.

## Evidence timeline

The results describe different tasks, controls and experimental versions. They are **not a continuous score series, a universal accuracy estimate, or a model ranking**. All new code handoffs below used internal Luna High unless otherwise indicated, pinned public repositories, and independent implementation agents given the plan rather than the hidden checks. Deployment of Striker itself does not require independent agents.

The repository's [historical scorecards](../../README.md), [draft-first experiments](../../draft-first/README.md), [transfer tests](../../transfer/README.md), and [figures](../../figures/README.md) remain available. Historical OpenCode/DeepSeek comparisons included regressions and incomplete invocations; subsequent Luna experiments are a separate measurement series.

- **Initial engineering exploration.** Tests included Click, attrs, Starlette, Requests, Jinja, serde_json and Rich. Correct-code functional gates often tied even when a separate source-derived compatibility case distinguished behavior (e.g. Starlette sync iteration, a Jinja subclass and Rich's tab-size fallback). Some reviews did not find the missing behavior; targeted fixes were known-case development, not new independent results. No general cross-model ranking was established.
- **Same-session challenge and portability.** In a no-tool-after-source-ingestion simulation, cachetools ordinary versus revised code passed 10/11 versus 11/11 frozen cases, and 0/3 versus 3/3 additional insertion/expiry cases. inih was 135/135 in every arm. pako was 16/16 in every primary arm; a same-session source challenge caught a separate raw-push case (0/3 to 3/3), and a later full-route known-case check caught a stale multi-member-window case (0/6 to 6/6). These do not imply that one critic prompt replaces all cards.
- **Individual card contribution.** Two real tasks (Pluggy and TinyXML2), with 28 card checkpoints per arm, showed 3 versus 7 material mechanism/test-precision findings under the strengthened per-card discipline (blind qualitative source/diff attribution, not executable scores). Confirmed no-ops are legitimate. Repeated checks remained; the first TinyXML2 resource plan's optimization did not survive its original implementation handoff.
- **Acceptance handoff.** Three code arms each passed d3-array 12/12 and Pathspec 19/19 (one invalid original Pathspec oracle was transparently corrected). Only the revised d3-array plan's generated tests rejected the deliberately inefficient but functionally equivalent batch mutation. Pathspec's FIFO mutation was caught by all sets. See the pinned fixtures below.
- **Resource card.** A separate known-case TinyXML2 full-route rerun still left O(R × D) repeated cycle-check work. The subsequent isolated resource-card revision transferred O(R + D) to actual code, with 30/30 functional checks on both sides. See measurements below.
- **Balanced route exploration.** Three new public repositories, nine independent implementations. Correct-code gates tied, while generated mutation rejection did not establish equivalence of all acceptance suites. Keep the fixed route for high-risk engineering work; no card is removed.

## Reproduce featured outcomes

### Pluggy: existing extension contract

Pin: [pytest-dev/pluggy@fd08ab5](https://github.com/pytest-dev/pluggy/tree/fd08ab5f811a9b2fa9124ae8cbbd393221151e2c). One adjacent 05-contract ablation on a transactional registration task. Both code versions passed 13/13 frozen cases; the separate documented custom-parser probe failed before and passed after the card. The source-backed plan preserved a previously legal extension's observation of an already-discovered HookCaller.

The [fixture directory](pluggy/) contains both adjacent plans and patches (c6 before, c5 after), the full functional gate, separate visibility diagnostic and outputs. Apply each patch to a separate pinned checkout. Use the repository's normal generated version metadata (setuptools-scm 8.3.1; tag 1.6.0 in the original experiment), set PYTHONPATH to that checkout's src, and run gate.py and posthoc-discovery-visibility.py. The error trace's temporary directory prefix is normalized in this public copy. This probe was discovered after the original gate was frozen; it is not extra credit in the primary numerator.

### d3-array: enforce the resource claim

Pin: [d3/d3-array@24c015e](https://github.com/d3/d3-array/tree/24c015e4d894ee44af6cf6a2cc9e300b1885b0d9). Add batched quantiles to the existing public package. Ordinary, strengthened-card, and acceptance-handoff implementations all pass 12/12 primary and 3/3 separate compatibility diagnostics, including built package checks. Each correct version prepares and sorts once. The new acceptance-handoff plan also selected reuse of quantileSorted (6 nonblank function lines versus 22), which is an implementation simplification rather than a measured speed claim.

Deliberately replace each implementation with equivalent outputs but repeated scalar quantile computations. At 2,048 retained values and 127 probabilities, the mutant materializes 262,144 elements (128 calls) rather than 2,048 (one call). All original functional/outer-accessor checks still pass. The ordinary and prior reviewed own test suites report 19/19 each; the acceptance-handoff own suite reports 20/21, specifically detecting 81 instead of one materialization for 80 probabilities. Posthoc mutation, not a held-out score.

[d3-array fixtures](d3-array/) include exact correct/mutant patches, gates and diagnostic outputs. Apply one complete patch against a clean pinned checkout (a mutant patch includes the complete wrong implementation). Install the lockfile dependencies and run the project's Vitest suite. Run node gate.mjs CHECKOUT and node gate.mjs CHECKOUT dist/d3-array.mjs after building. The mutant test failure must be the resource assertion, not a numeric result failure. HANDOFF mapping: c2 ordinary, c3 previous, c1 acceptance handoff.

### TinyXML2: isolate one expanded resource card

Pin: [leethomason/tinyxml2@57eea48](https://github.com/leethomason/tinyxml2/tree/57eea48c5bfc354ac45d53b2eb499e66c80d63e0). Contiguous sibling range splice, preserving node identity and rejecting invalid/cyclic moves atomically. Exact same full plan snapshot before and after the generic expanded resource card, separate same-model code handoffs. Both 30/30 corrected functional cases and existing xmltest passed (540/529 passes, different additional test counts, no failures).

| Workload (R moved nodes, D depth) | Before cycle visits | After cycle visits | Before splice median | After splice median |
| --- | ---: | ---: | ---: | ---: |
| 2,048 / 32 | 71,715 | 2,081 | 0.228 ms | 0.021 ms |
| 8,192 / 512 | 4,219,395 | 8,705 | 16.793 ms | 0.111 ms |
| 8,192 / 1,024 | 8,414,211 | 9,217 | 35.014 ms | 0.114 ms |

The actual code changes a nested repeated range/ancestry scan to one ancestry traversal plus at most one range scan, O(R + D) time and O(1) auxiliary space. Loop visits were counted in separately instrumented copies, not CPU instructions; median complete splice call was measured on uninstrumented code with g++ C++11 -O2 -DNDEBUG, 11 samples, tree creation excluded. Deep success and cycle rejection outputs were both checked. Timing is descriptive for this specific workload, not a target or universal speedup.

[TinyXML2 fixture directory](tinyxml2/) contains the original brief, before/after plans, card text, two actual code patches, corrected gate (historical pointer typo correction documented), regression adapter, instrumenter and exact measurements. Use c2 before and c1 after. Apply patches with CRLF-aware whitespace checks; run:

```sh
python gate-corrected.py CHECKOUT
python regression.py CHECKOUT
g++ -std=c++11 -O2 -DNDEBUG -I CHECKOUT posthoc-resource-bench.cpp CHECKOUT/tinyxml2.cpp -o bench
./bench
python measure-visits.py CHECKOUT instrumented.cpp
g++ -std=c++11 -O2 -DNDEBUG -I CHECKOUT visit-probe.cpp instrumented.cpp -o visits
./visits
```

This task inspired the resource revision and must be treated as known-case development, not evidence of independent transfer. Sanitizers and CTest were not run.

## Balanced route — exploratory, not default

Compare full U (acceptance handoff and expanded resource card) with B (same 38 original reference files, seven core checks plus applicable specialists), and ordinary D. All arms on each new source pin shared a frozen complete ordinary draft.

| New repository task | D gate | U gate | B gate | B cards / U cards |
| --- | ---: | ---: | ---: | ---: |
| python-json-pointer · token-relative path | 20/20 | 20/20 | 20/20 | 10/14 |
| Emittery · once timeout and cleanup | 23/23 | 23/23 | 23/23 | 13/14 |
| cJSON · unsorted batched borrowed-pointer lookup | 26/26 | 26/26 | 26/26 | 10/14 |

All actual regression suites passed. JSON Pointer own tests rejected an incorrect raw-string prefix mutant in every arm. Emittery own suites all reported a failure when timer cancellation was deleted: full U used an explicit operation assertion; ordinary/B passed assertions but the worker failed to exit due to the leaked long timer. These are different detection qualities. On cJSON all own suites and frozen functional checks passed the intentionally inefficient repeated lookup; measured at n=8192, m=2048, the mutant reads 8,375,606 links versus 8,191–8,192 in valid code. A plan's structural requirement is not proof its test was implemented.

B omitted 9 of 42 card opens. Including the route manifest and SKILL entry text, literal loaded instruction words were 19,426 versus 20,343 (about 4.5% fewer, not tokens or wall-clock time). The complex Emittery task actually used more instruction text. Independent plan audit found no distinct specialist loss on the first two tasks; full cJSON plan specified stronger late-invalid and build/consumer checks. Both correct-code implementations passed actual C89, C/C++ and static/shared consumer checks, with no established general advantage of shorter routing. Retain the full route while testing a more conservative compact manifest. A compact selection-only follow-up on these known tasks chose 8, full 14, and 10 cards; its full code review was not executed.

[Balance data and reproducible patches](balance/) include exact source pins, selected routes, per-arm raw functional/mutation gates, source-resource measurements, and the two **experimental, not installed** route-selection manifests. The primary tests are separated from posthoc mutations and other diagnostics. See summary.json and handoff-map.json. Apply patches against source at the recorded pin, use the public branch's own normal test conventions, and run the external gates. JsonPointer: Python unittest; Emittery: AVA with delay/p-event and nz declarations (XO not installed in lab); cJSON: C89 compile, regression.py compiles the 18 default Unity executables. CMake/sanitizers not verified. Do not mix gate counts across different tasks or infer token cost from literal word count.

## Stability and repair follow-up (experimental)

[Six paired Luna High reviews, blind Astra ratings and six independent implementations](stability/README.md) compare the current U route with one additional focused-closure pass Q. U beats the shared ordinary draft across the three new tasks; Q improves aggregate planning scores but introduces material regression evidence. Neither Q nor subsequent generic regression guards are enabled. The [repair diagnostics](stability/repair/README.md) isolate observed failures in disposable code copies and preserve the original benchmark results. [New research hypotheses](stability/hypotheses.md) are untested proposals, not release behavior.
