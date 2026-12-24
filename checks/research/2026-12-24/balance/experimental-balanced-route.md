## Balanced repository route — after the complete ordinary draft

Keep the mandatory core and select specialists by the actual risks in the draft and inspected project, not the repository name or language. Do this before opening the first card: choose applicable cards from the following ordered route using their short selection criteria. No separate reviewer, script or journal is required. There is no target card count: if applicability is uncertain or significant, include the specialist. In a complex change it is appropriate to run all cards. A specialist is omitted only when its distinctive question is genuinely irrelevant or the answer to it is already established by concrete evidence, not merely because the draft mentions it.

| Card | Select when |
| --- | --- |
| [01-path](repository/01-path.md) | Always. End-to-end requested behavior and actual entry point. |
| [02-ownership](repository/02-ownership.md) | Always. Current producer/consumer and authority. |
| [02b-inputs](repository/02b-inputs.md) | Multiple input paths, derived/cached/in-flight inputs, incompatible representations or versions. |
| [03-invariant](repository/03-invariant.md) | Always. Independent rule and discriminating case. |
| [04-rival](repository/04-rival.md) | Always. Strongest cheaper real alternative. |
| [05-contract](repository/05-contract.md) | Public API/behavior changes, multiple callers or modes, ownership transfers, legacy behavior, extension seams. |
| [05b-operation](repository/05b-operation.md) | Always. Actual difficult operation and consumer. |
| [06-failure](repository/06-failure.md) | Atomic changes, failures with partial effects, retries, interruption, cancellation, lifecycle or concurrent activity. |
| [07-resources](repository/07-resources.md) | Resource or latency requirement, growing work or retained state, repeated work, large input/scale, or uncertain cost. |
| [08-oracle](repository/08-oracle.md) | Always. Independent, discriminating tests and actual implementation boundary. |
| [09-delivery](repository/09-delivery.md) | Staged migration/release, separate generated or deployed artifact, rollout/rollback, coupled increments. |
| [10-objection](repository/10-objection.md) | Consequential caller/receiver assumption, multiple consumers, version/timing mismatch or source disagreement still requiring a distinct adversarial trace. |
| [11-closure](repository/11-closure.md) | Several interdependent operations, difficult composition, unresolved state transfer or quantitative update, risk that first increment cannot deliver the whole request. |
| [final-review](final-review.md) | Always last. Cross-section executable consistency and acceptance handoff. |

Keep a compact chosen order and reason for each omitted specialist in current working context, not in the delivered plan. Process selected cards one at a time in this order; the fixed Next card links in their text are the canonical full route, not additional directions in balanced mode. If a later check discovers a relevant risk, insert its unchecked specialist before the final review; do not loop through a card already completed. Do not silently drop a selected card. If an omitted card's distinctive risk remains unsettled, add that card rather than declaring review complete. The final review checks this coverage against the latest plan before delivery. A user who requests all cards gets the original complete linked chain. In chat-only mode with supplied card text, use the same selection and report unavailable evidence honestly.
