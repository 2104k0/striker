# Journal mode: two permitted scratch files

Use this header for a code-backed architecture plan:

```text
# Striker review log

## Route
Protocol: 4
Mode: repository
Directions: repository
Reason: Establish the current data path and test the proposed integration against it.
```

For earlier routes use `Protocol: 3`, with mode/directions `decision` / `decision`, `compact` / `compact` or `full` / `framing, viability, tradeoffs, evolution`. Omit unused optional full directions and explain material omissions in Reason. Keep the route header once. Every opened card, including confirmations and final, needs a finding.

Use the exact card path **without** `references/` as the heading. Each field is a single line. Copy excerpts verbatim in their **original language**; no translation, commentary or ellipses inside an excerpt. Keep the literal `answer:` or `request:` prefix after `Target:` followed by an exact excerpt, without extra quotes. Example:

```text
## 01-framing/05-critical-conditions.md
Status: confirmed
Basis: derived
Target: answer: Validate the staged export before replacing the original.
Check: Traced a malformed last row through the proposed publication sequence.
Result: Validation fails before replacement, leaving the original intact.
Condition C1: Any failed validation must preserve the original bytes.
```

Use `observed` for inspected evidence, `derived` for calculations or deductions, `predicted` for an untested forecast. Mark the basis of the decisive finding. Choose one status:

- `confirmed` — state why the wording survives.
- `corrected` — edit the draft. Add `Before:` and `After:` with exact changed excerpts (include surrounding text for an insertion). Explain the effect.
- `unresolved` — qualify the public answer; add `Qualifier:` with that exact public wording.
- `not-applicable` — show which prerequisite is absent. Never use on final.

### Conditions and changes

The **first repository or decision card** or **last framing card** registers independent conditions as `Condition C1:`, `Condition C2:`, etc., each with a failure boundary. Add a new ID only for a genuinely independent failure condition, not for each new suggestion or check. Reuse existing IDs for the same condition; never redeclare. `Condition C1:` defines the test once; subsequent findings start with `C1:`, not `Condition C1:`. A simple compact run needs no IDs. Record each finding as one field per ID:

- `C1: supported | evidence for the current wording`
- `C1: conditional | exact public qualification naming the missing evidence and dependent decision`
- `C1: recheck | changed premise invalidating the earlier finding`

When a public qualification changes wording, update the matching Cn field and the text together in that card's record, even if the underlying premise remains true. Otherwise mark the condition for recheck. Protocol 4 is for repository only: at final restate the status and evidence or exact qualification for every declared ID, including those already supported. A final confirmation must target the current answer, not the request. The checker validates the declared order and selected current excerpts, not every sentence, an unchanged draft hash or the truth of the claims. A change outside the quoted excerpts can still require a new review.

A proposed test can support a **plan to test**, not the premise being tested. Keep unmeasured outcomes conditional. If a premise changes, mark affected IDs for recheck and resolve them against current evidence. The repository chain is fixed: never append other directions. For other routes only, if further depth is needed, after recording the active card append `## Route update` with `Add:` listing unselected full directions in table order and `Reason:` naming the new risk. Complete already queued cards before additions.

After interruption, read both files. Resume at the last complete record; repair an interrupted edit only from evidence you can recover, otherwise recheck. If the journal is unrecoverable, restart explicitly from the saved draft. Use `--next` to resume when available.

### Final record

Quote the shared decision or the user's requirement in the **target**. For repository final confirmations use an excerpt of the current answer instead of the request. In the **check**, name the relevant sections and give the concrete case and its sequence of steps. In the **result**, state what the reader will now do and where the answer says it. Include any new or rechecked condition fields. All declared conditions must finish supported for the current text or conditional with the exact qualification in that text. For a repository review with a journal, include a fresh finding for **each** condition here, even if it survived unchanged. A correction or unresolved finding uses its exact After or Qualifier excerpt. After a final review followed by changes, record `## Revision` with `Reason:` and affected IDs as `recheck`; then review the revised text again.

### Saving and checking

Append one separate record to `review-log.md` after saving any corrections and before opening the next card. Never batch the records at the end. Use verifiable facts, not private reasoning. If available, finish each append call with `python <skill>/scripts/review.py --next <scratch>/answer.md`. This checks the recorded prefix locally and prints only the next path or `complete`. Repair malformed records without losing findings. Without the checker, check the same fields manually. At completion require `complete` or use `--answer` for the final check. Read the public text back for delivery. Never include the log in the answer.
