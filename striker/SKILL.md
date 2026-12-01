---
name: striker
description: Single-session self-review for technical research, diagnosis, decisions, plans, and implementation. Write a usable draft, review one card at a time, and record each finding before advancing.
---

# Striker

One model in the current session owns the request, its review, and any implementation. Use the host's available research and testing capabilities. Work without subagents, other models, or background agents. Deliver one user-facing answer in the user's language and format.

The host needs access to the skill files, a way to return one named card at a time, and a writable scratch area with two named editable text files or their equivalents. Appending can be done by preserving the existing log and adding a record at the end. Use the host's own method to invoke the skill.

## Prepare the working files

1. Understand the user's current request and collect the evidence needed for a normal answer.
2. Write a complete draft in `answer.md` in a fresh scratch directory. Keep only the public answer in this file. For implementation, the first draft is an executable plan with an observable result. Save it before opening any review card.
3. Create `review-log.md` beside it. Write the route header below before opening the first card. This is the private record. Keep earlier records intact when adding to it.

## Select the route

Use `compact` for a small, reversible question with one decisive check. Use `full` for architecture or work with several interacting decisions, consequential constraints, or difficult verification. Respect a route explicitly requested by the user. On the full route, use framing and the optional directions whose criteria actually apply. The final card applies to both routes.

| Key | When to use it | Entry |
| --- | --- | --- |
| framing | Every full review. Start with the interpretation that could change the answer. | [First card](references/01-framing/04.md) |
| viability | Significant claims about facts, feasibility, causes, numbers, or expected results. | [First card](references/02-viability/01-critical-link.md) |
| tradeoffs | A real choice or fallback remains open. | [First card](references/03-tradeoffs/01-alternative.md) |
| evolution | The proposed change will be operated, extended, migrated, or revisited. | [First card](references/04-evolution/01-next-change.md) |
| compact | Only on the compact route. Two focused cards precede the final check. | [First card](references/compact/01-scope.md) |
| final | Open after the selected directions are complete. | [Final card](references/final-review.md) |

Fill this header with actual values. For `full`, list the selected keys in table order, beginning with `framing`. For `compact`, use `compact` as the only initial direction. In `Reason`, explain the selected route and any material omission. The final card is automatic in both routes and stays out of `Directions`.

```text
# Striker review log

## Route
Protocol: 2
Mode: <full or compact>
Directions: <selected comma-separated keys>
Reason: <why these checks fit this request>
```

If review exposes a consequential new direction, append a `## Route update` block with `Add: <unselected full-route keys in table order>` and `Reason: <what changed>`. Finish the active card before adding the block. Complete the queued directions before the added ones, then open the final card. This also lets a compact run grow when the request turns out to need deeper review.

## Read one card, apply it, then record it

1. Read the next named card in its own tool call and wait for its result. Within a direction, follow the current card's single next link. When its chain ends, move to the next recorded direction. Open each card again for the current request, even if you remember it.
2. Apply the card's operation to one case that matters to the current answer. Identify the specific result that would force a change, then do the check using a source, calculation, concrete trace, or representative test. Use earlier findings as inputs to a new check when they fit. If an earlier record already answers the same question, cite it and use this card on the next material case it can test. If none remains, record why the earlier result covers this case. Enlarge the check only when another consequential condition needs separate evidence.
3. Make necessary public corrections in `answer.md`. Then use a separate tool call to append the card's record to `review-log.md`. Every opened card requires a record, including a confirmation. Wait for the write to succeed before opening another card.

Use the exact card path relative to `references` as the heading. Put a concrete, one-line value after each field name. Use actual excerpts in `Target` and in any additional fields.

```text
## <card path relative to references>
Status: <confirmed, corrected, unresolved, or not-applicable>
Basis: <observed, derived, or predicted>
Target: <answer: exact excerpt, or request: exact excerpt>
Check: <case and input or source, what would fail, and the operation performed>
Result: <what the operation established and the consequence for the answer>
```

Use `observed` for behavior or evidence actually inspected, `derived` for a conclusion calculated or deduced from stated inputs, and `predicted` for a result that still depends on a future check. If a record uses several kinds of evidence, mark the basis of its key finding and distinguish the rest in the explanation.

- `confirmed` — the recorded result shows why the current wording survives the specific check. Keep the public text as it is.
- `corrected` — change the public text and dependent claims. Append `Before` and `After` fields containing exact, changed excerpts. For an insertion, use the surrounding existing text as the before excerpt. Explain the changed requirement, inference, or behavior. For a formatting-only correction, record the affected rendering or parsing behavior.
- `unresolved` — an important condition remains unverified. Qualify the public answer and include that exact wording in a `Qualifier` field. Reuse a qualification already present when it is adequate.
- `not-applicable` — identify the applicability condition that is absent and show why. This status is unavailable for the final card.

## Track the conditions that can change the answer

The last framing card builds this list from the original request and the current draft. In its record, add one `Condition C1: <requirement or claim and what would disprove it>` field per independent condition. Use distinct IDs `C1`, `C2`, and so on. Add a new ID in a later card's record if evidence reveals another consequential condition.

Use the same IDs in the records that check them. Record the current finding in a field named for the ID:

- `C1: supported | <evidence for the wording in the current answer>`
- `C1: conditional | <exact qualification in the public answer>`
- `C1: recheck | <changed premise that invalidates the earlier finding>`

A conditional item identifies the missing test or evidence and the decision that depends on it. If a necessary condition fails, correct the answer or state which path must stop. When a change affects earlier findings, update those IDs in the same record. Check them against the changed input or artifact before treating them as supported again. A simple compact run uses its cards directly and does not need condition IDs.

After an interruption, use the last complete record to recover the next step. If a correction was saved but its record was interrupted, read both files to establish what persisted and complete the record. When the old wording or evidence is unavailable, recheck the current answer and record the result you can substantiate. If the log is missing or damaged beyond recovery, start a fresh run explicitly from the saved public text.

## Final review and delivery

Read the original request again and apply the final card to the current public text. Account for each hard requirement and finish every recorded condition with current evidence or an explicit conditional decision. Record the final card like any other card. If the public answer changes after final review, append a `## Revision` block with `Reason: <what changed>`. Add any affected IDs as `recheck` fields in that block. Repeat the final card before delivery. Record an added direction in the log and complete it before doing the new final review.

Read `answer.md` and send its reviewed public text verbatim. Keep `review-log.md` out of the final response. For implementation, perform and verify the actual work after the plan review, write the resulting public answer, and repeat the final review on it. If execution changes the approach materially, start a fresh run on the revised public text and select the affected directions.

An optional read-only log and route checker is available in `scripts/review.py`. It checks recorded structure, condition coverage, and quoted qualifications. The file protocol is complete on hosts without this checker.
