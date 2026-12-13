---
name: striker
description: Plan architectural changes against real code and review engineering decisions, investigations and implementations. Use for consequential tradeoffs, uncertain assumptions or an explicit Striker review, not routine edits.
---

# Striker

Use one model in the current session. No delegation, second model or background work. Follow the user's language, format and scope. A plan is not permission to implement. Review evidence, not confidence: a plausible trace is not a measurement.

## Choose a route

Honor an explicit route. Otherwise choose by what the user needs **now**:

- **repository** — default for an architectural change, large feature, redesign or migration in an existing codebase you can inspect. Use this instead of full for such plans, even when the user gives just one sentence. Start at the first repository card, not the generic framing cards. Complete its linked chain and any explicitly queued directions, then final.
- **full** — default for other architecture or open-ended planning, interdependent choices, consequential commitments and complex implementation. A short planning horizon does not make the decision simple. Start with framing. Include viability, tradeoffs and evolution when feasibility, competing approaches and future operation all matter. Select directions by risk, not by time or token cost.
- **decision** — one bounded choice with known dependencies, or an explicit request for this route. For a plan spanning multiple systems, requirements or life-cycle stages prefer the applicable route above.
- **compact** — a small reversible task with one decisive check.

| Key | When to use it | Entry |
| --- | --- | --- |
| framing | Every full review. | [First card](references/01-framing/04.md) |
| viability | Facts, causes, feasibility, numbers or acceptance tests matter. | [First card](references/02-viability/01-critical-link.md) |
| tradeoffs | A real choice or fallback remains open. | [First card](references/03-tradeoffs/01-alternative.md) |
| evolution | Operation, extension, migration or exit matters. | [First card](references/04-evolution/01-next-change.md) |
| repository | Code-backed architecture route only. | [First card](references/repository/01-path.md) |
| decision | Decision route only; four linked checks. | [First card](references/decision/01-boundary.md) |
| compact | Compact route only; two linked checks. | [First card](references/compact/01-scope.md) |
| final | Last on every route; never list it in Directions. | [Final card](references/final-review.md) |

## Review in separate iterations

For **repository**, start with a provisional statement of the required change and what would prove it. Open the first card now, before a broad survey or settling on a solution. Develop the plan as evidence comes in. For all other routes, inspect the entry point and draft a usable answer before the first card. For implementation, review an executable plan first.

Read each selected card, but test only real prerequisites. For a stateless change, a transformation, caller boundary or invalid input can matter more than lifecycle. If no equivalent risk exists, mark it not applicable with the reason; never invent a second writer, irreversible step or failure just to fill a card.

For a **repository** plan, keep three small working exhibits up to date: a trace of what runs today, the replacement operation with a single owner for each effect, and a test case on which they differ. Correct these as you go. The user needs the resulting engineering facts and decisions, not a diary or private reasoning.

Use the same loop in both modes:

1. Read only the current card in its own tool call. Wait for the result. Follow its single next link only after the check. At chain end continue with the next selected direction, then final. Never batch, preload or skip cards. Start fresh on a new request.
2. **Repository: each link needs evidence.** Before following Next, test one live boundary where different behaviour would change this card's recommendation. Use a project tool now to check the decisive body, caller, configuration or assertion. When a card names a source to inspect, do that before the next card. Reuse an earlier observation only if it resolves this exact question. Keep the behaviour, its file and symbol, and the decision it confirms, changes or limits. A filename, unexecuted test or repeated fragment isn't evidence.
   Search for symbols, then read the relevant bodies. Never march through a file in small windows or repeat a range that taught you nothing. If a read stalls, change the question: find the writer, caller or a test. If a different lead still leaves no way to decide, state the gap and make the dependent choice conditional. Move on when the decision is supported or bounded.
3. Apply the result to the draft: what fact or counterexample supports, changes or limits the next step? Repair dependent claims. Keep verifiable findings, not a reasoning transcript. Never invent paths, behaviour or measurements. If a card is inaccessible, name the gap instead of claiming completion.

**Read-only mode** (including OpenCode Plan, or without two permitted scratch files): keep the draft, findings and open conditions in context. No journal, writes or checker. Don't work around permissions. Deliver only the reviewed answer. Do not print the route, card titles, condition IDs or journal. Explain the limitation if the user requested a durable audit.

**Writable scratch:** read [file mode](references/journal.md) before the first card. Use fresh private scratch outside project changes. Keep only the public draft in `answer.md`. Start `review-log.md` beside it. After each card, including final, save corrections and append a separate record before the next read. When available, finish each append call with `python <skill>/scripts/review.py --next <scratch>/answer.md`. The checker scans links locally, validates the saved prefix and prints the next path or `complete`, never the next card's text. Fix malformed records before advancing. Without it, check the same fields manually.

## Deliver

Apply final review to the current text and latest request. Close every condition with evidence or an explicit conditional decision. For implementation, perform and verify the authorized work after plan review, then replace the plan with the public result. A change after final review requires another final review. In file mode first record `## Revision` with `Reason:` and affected IDs as `recheck`; in read-only mode recheck the affected claims in context. If new evidence changes the approach, recheck affected conclusions and conditions. Restart only if the previous checks no longer apply to the revised task.

In file mode, `--next` must report `complete` if used; `--answer` is the equivalent final-only check. Fix format errors in place without dropping earlier findings. Resolve genuine omissions; never invent evidence to satisfy the checker. Read back and deliver the reviewed public text verbatim. In context-only mode deliver the reviewed answer directly. Keep the private journal out of the reply.
