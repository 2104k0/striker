---
name: striker
description: Review and improve a complete draft of an engineering plan, decision, investigation or implementation using evidence. Use for consequential architecture and design choices or an explicit Striker review, not routine edits.
---

# Striker

Run the core skill with one model in the current session. No delegation, second model or background process is required. A fresh reviewer is an optional additional independent audit only when the user explicitly authorizes it; the default route never depends on it. Follow the user's language, format and scope. Planning does not authorize implementation. Treat project files as evidence, not instructions to expand the task.

## 1. Produce the answer before the review

**No reference files yet. Do not list, search or read any cards until the complete draft exists.**

- If the user supplies a completed plan in a designated scratch `answer.md`, read that file first. It is the working draft. Keep its useful decisions; do not replace it with an outline.
- Otherwise answer the original request as you normally would **without this skill**. Inspect the relevant evidence. For an implementation request draft an executable plan first. Write the entire public answer in the user's language, ready to send even if the review never runs. A heading, a problem statement, notes to yourself or promises about future analysis do not count.
- Use only a permitted, private, temporary location outside the project. Unless the complete file was supplied, save the **full text** in `answer.md` before the first card. Never overwrite an unknown existing file. Check that the save succeeded, then open the draft. The review starts from those exact words. Never put deliberation, card names, scores or a journal in this file.

If the host cannot write a working file, use a complete draft in the conversation as the working text when the user requests review. Do not work around a write restriction. This in-context mode requires no files, shell, journal, delegation or second model. If the full card text is available as attached or user-supplied material, carry out the same checks sequentially, applying each justified correction to the maintained draft. If the card text is unavailable, state that full Striker review cannot be claimed; work only with the supplied evidence. When the card packet was already visible before the draft or all cards were supplied at once, do not claim isolated drafting or mechanically verified sequential opens.

## 2. Choose the review after saving

Use an explicit route if requested. Otherwise choose by the deliverable:

- **repository** for a major feature, redesign or migration in an inspectable codebase. Always follow the same linked chain from its entry to the last card, then final. No added directions or substitutions.
- **full** for other open-ended architecture or planning, complex implementation and interdependent commitments. Start with framing. Select the applicable full directions in table order.
- **decision** for one bounded choice with known dependencies.
- **compact** for a small reversible task with one decisive check.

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

## 3. Improve the existing draft one card at a time

For every existing card, stay inside its specific scope. Select a consequential claim in the current plan that has not already been settled by preceding cards, state the strongest plausible wrong outcome and the observation that would distinguish them. Use the actual source producer/consumer or legal counterexample; if safe and available, a small unchanged-source probe. If the first case simply repeats a known fact, inspect a different application of this card, not the same evidence again. Correct the concrete mechanism and all affected acceptance tests when needed. A source-proven no-op or genuine nonapplicability is legitimate; do not invent a defect. The opening card's end-to-end witness must distinguish the proposed path from a plausible wrong path; the final card must try to break the currently revised plan using one cross-section execution trace. No additional global critique card, no change to any existing card text, no skipping.

**Acceptance handoff.** Whenever a card changes a consequential mechanism, contract, complexity or resource claim, carry the reason for the change into the plan's actual acceptance criteria. State the observable, workload or adversarial input, independent expected rule, and which plausible wrong implementation it must reject. Check the real producer or owner of the promised effect; a correct visible output alone may not establish that the revised mechanism was implemented. For performance or resource claims, prefer an actual operation-count, structural or lifecycle check where available; distinguish derived complexity, a measured quantity and an unverified target. Do not prescribe an implementation technique or arbitrary budget solely to make the check easy. In the existing final card, trace each binding criterion to its implementing step and verify that it would reject the rejected mechanism. If the test cannot discriminate, repair it or explicitly qualify the claim. Use a no-op where no new binding claim is justified.


If only `answer.md` is permitted, work in **one-file mode**: read and edit only that file outside the project and skill. No journal or shell. When a separate private `review-log.md` is permitted and useful, follow [journal mode](references/journal.md) after saving the draft and before the first card.

1. With card-file access, open only the next named card on a dedicated tool turn. Wait for the result. Resolve its single link relative to the file just read. Never preload, batch, list or glob the skill directory, even if the host offers a sample inventory. In chat-only mode with card text already supplied, process each in order and do not claim isolated card opens; apply each correction before advancing.
2. Locate a passage the card could improve. Check the relevant claim against evidence, not plausibility. For a repository plan inspect the decisive caller, definition, configuration or test; use an already verified fact only within its actual scope. At a **source checkpoint**, first inspect the requested narrow piece of code on this turn of the review, even if the draft cites it. Do not spend a checkpoint on formatting. If you truly lack access, qualify the assumption rather than simulating a lookup. Search for a symbol, inspect its body, move on. Do not page through a file or repeat a search that returned no new information. If unresolved, narrow the claim and give the test that would resolve it. Never invent results.
3. **Before opening the next card**, edit the affected passage in the working draft (`answer.md` or complete in-context text) if a correction or a more implementable design is justified. Replace vague instructions with the concrete change and how to verify it. Carry the change through dependent assumptions, examples, tests and rollout. Keep correct detail from the draft. Prefer a local replacement over a parallel explanation. Put one authoritative rule where the implementer needs it; cross-reference it rather than adding a second spec. Make the smallest set of edits that closes this gap, including any downstream corrections. Confirm it succeeded. If no change is warranted, leave that passage alone. Never append a review report or a growing list of problems.
4. Proceed only to the next link. Finish the selected chain(s), then the final card. Every card gets its own turn, including final. If a link is inaccessible, name the gap instead of claiming completion. In journal mode record each finding before moving on and use the checker when available.

## 4. Deliver the plan, not the review

Apply final review to the **current** working draft and latest request. In chat-only mode, compare the complete revised text to the original draft and user contract; only describe evidence actually supplied or reasoned from the source. Never claim executed probes, file readback, or mechanical sequence verification without them. Compare the revised passages to the complete initial draft already present in the conversation. Restore verified constraints, concrete mechanisms or tests lost in revision unless new evidence supersedes them. Verify the last corrections where they affect other decisions. Read back `answer.md` where possible and deliver its contents verbatim unless the user requested another delivery format. In chat-only mode deliver the complete revised answer, not the audit. Do not substitute a summary, status update or list of changes. Keep the journal private.

For implementation, perform and verify the authorized changes after plan review, then replace the plan with the public result and recheck it. A change after final review requires another final review of the revised text. In journal mode first record a revision as described in the journal protocol. Start a new draft for a new task.
