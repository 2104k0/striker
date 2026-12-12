---
name: striker
description: Review engineering decisions, architecture plans, investigations and implementations against concrete evidence. Use for consequential tradeoffs, uncertain assumptions or an explicit Striker review, not routine edits.
---

# Striker

Use one model in the current session. No delegation, second model or background work. Follow the user's language, format and scope. A plan is not permission to implement. Review evidence, not confidence: a plausible trace is not a measurement.

## Choose a route

Honor an explicit route. Otherwise choose by what the user needs **now**:

- **decision** — choose a direction or plan the next stretch of work, including architecture under uncertainty. Give a recommendation, the strongest competing path, what would change your mind and a feasible next step.
- **full** — audit a design or implementation across interacting constraints, verify a consequential commitment (e.g. cutover), or carry out complex work. Start with framing and select relevant directions in table order.
- **compact** — a small reversible task with one decisive check.

| Key | When to use it | Entry |
| --- | --- | --- |
| framing | Every full review. | [First card](references/01-framing/04.md) |
| viability | Facts, causes, feasibility, numbers or acceptance tests matter. | [First card](references/02-viability/01-critical-link.md) |
| tradeoffs | A real choice or fallback remains open. | [First card](references/03-tradeoffs/01-alternative.md) |
| evolution | Operation, extension, migration or exit matters. | [First card](references/04-evolution/01-next-change.md) |
| decision | Decision route only; four linked checks. | [First card](references/decision/01-boundary.md) |
| compact | Compact route only; two linked checks. | [First card](references/compact/01-scope.md) |
| final | Last on every route; never list it in Directions. | [Final card](references/final-review.md) |

## Start with a draft

Inspect the latest request and relevant evidence, including the actual entry point or current configuration when available. Draft a usable answer **before** opening any card. For implementation, draft an executable plan first.

**With writable scratch:** use a fresh, private scratch directory outside project changes. Save only the public draft in `answer.md`. Start `review-log.md` beside it with this header. Replace Mode and Directions for other routes: `compact` / `compact`, or `full` / `framing, viability, tradeoffs, evolution` omitting unused optional directions. Explain material omissions in Reason.

```text
# Striker review log

## Route
Protocol: 3
Mode: decision
Directions: decision
Reason: Choose a feasible next step under a fixed time budget.
```

**Without two permitted scratch files** (e.g. a read-only planning session): keep the draft, findings and open conditions in context. Follow the same card order and checks, but skip all file writes, journal syntax and linting. Do not work around permissions, claim a journal exists, or invent tests. If an auditable log was requested, explain the limitation. If a card cannot be read, identify the gap rather than claiming a completed route.

## Review one card at a time

1. Read only the next named file relative to this skill in its own tool call. Wait for the result. Follow its single next link; at a chain's end continue with the next selected direction, then final. Reopen cards for each new request.
2. Identify a concrete observation that would change the draft. Check it using a source, calculation, trace or representative test. Reuse an earlier result only for the same scope. Correct the public draft and dependent claims together.
3. **Stop after each card.** In file mode, save any corrections to `answer.md` and append that card’s record to `review-log.md` in a separate call. Both must succeed before the next read. Never batch records at the end. Every opened card, including a confirmation and final, needs a finding. Record verifiable facts, not a reasoning transcript.

### Journal format (file mode only)

Use the exact card path **without** `references/` as the heading. Each field is a single line. Keep the literal `answer:` or `request:` prefix after `Target:` followed by an exact excerpt, without extra quotes. Example:

```text
## decision/01-boundary.md
Status: confirmed
Basis: derived
Target: answer: Leave the current storage format unchanged.
Check: Compared the 12-hour budget with the 20-hour lower bound for conversion.
Result: Conversion alone overruns by at least 8 hours.
Condition C1: The selected work, including verification, must fit in 12 hours.
```

Use `observed` for inspected evidence, `derived` for calculations or deductions, `predicted` for an untested forecast. Mark the basis of the decisive finding. Choose one status:

- `confirmed` — state why the wording survives.
- `corrected` — edit the draft. Add `Before:` and `After:` with exact changed excerpts (include surrounding text for an insertion). Explain the effect.
- `unresolved` — qualify the public answer; add `Qualifier:` with that exact public wording.
- `not-applicable` — show which prerequisite is absent. Never use on final.

### Conditions and changes

The **first decision card** or **last framing card** registers independent conditions as `Condition C1:`, `Condition C2:`, etc., each with a failure boundary. Add newly discovered conditions on later cards. Reuse IDs, never redeclare. A simple compact run needs no IDs. Record each finding as one field per ID:

- `C1: supported | evidence for the current wording`
- `C1: conditional | exact public qualification naming the missing evidence and dependent decision`
- `C1: recheck | changed premise invalidating the earlier finding`

A proposed test can support a **plan to test**, not the premise being tested. Keep unmeasured outcomes conditional. If a premise changes, mark affected IDs for recheck and resolve them against current evidence. If further depth is needed, after recording the active card append `## Route update` with `Add:` listing unselected full directions in table order and `Reason:` naming the new risk. Complete already queued cards before additions. In context-only mode adjust the queue directly.

After interruption, read both files. Resume at the last complete record; repair an interrupted edit only from evidence you can recover, otherwise recheck. If the journal is unrecoverable, restart explicitly from the saved draft. Optional read-only helper: `python <skill>/scripts/review.py --next <scratch>/answer.md` checks the recorded prefix and prints the next path without opening a card for review.

## Deliver

Apply final review to the current text and latest request. Close every condition with evidence or an explicit conditional decision. For implementation, perform and verify the authorized work after plan review, then replace the plan with the public result. Any post-final change needs `## Revision` with `Reason:` and affected IDs as `recheck`, then another final review. If the approach changed materially, restart on the revised draft.

In file mode, if Python is available, check `python <skill>/scripts/review.py --answer <scratch>/answer.md` before delivery. Fix format errors in place without dropping earlier findings. Resolve genuine omissions; never invent evidence to satisfy the checker. Read back and deliver the reviewed public text verbatim. In context-only mode deliver the reviewed answer directly. Keep the private journal out of the reply.
