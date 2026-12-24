# Earlier host and full-route checks

These observations belong to earlier package versions, not the current repository-route comparison. [Current results](../figures/README.md).

## Host checks

In isolated Linux projects, Codex CLI (`skills/list`) and OpenCode 1.19.6 (`debug skill`) discovered both project and user installs. OpenCode Plan used its real `skill` and `read` tools with a scripted local provider: five cards on the earlier decision route, all 18 on the full route at `1dc3336` and `8e2f302`. Codex discovery was checked with 0.177.4 on the earlier package and 0.172.0-alpha.2 on `1dc3336` and `8e2f302`. This checks file access, not model judgment. A separate `codex exec` test could not start a session because of a host socket-directory permission error.

## Earlier Luna High evaluation (before the decision route)

One paired dry run in fresh Codex chats used the same synthetic job-registry migration. Both ran GPT-6 Luna at High reasoning effort. One chat also received instructions to use Striker's full route.

| Measured result | Baseline | Striker full |
| --- | ---: | ---: |
| Time to complete | 1 min 32 s | 10 min 04 s |
| Reasoning tokens | 3,432 | 13,696 |

Both answers deferred cutover, correctly found that the retry queue could stretch rollback from seven minutes to seven minutes 45 seconds, and computed that 99 independent job families would be needed at zero errors.

Both misread the capacity schedule of an alternative. It had a constant 650 credits/s until cutover, giving a 78-minute cutover at the normal load. The baseline described the schedule as identical to another candidate's. Striker gave incorrect detailed timings based on a capacity drop the prompt did not specify.

Striker made the crash-before-conflict-commit state and the cutover reconciliation checks more explicit. It opened 18 distinct review cards and recorded four corrections. Its final response matched the saved draft. The optional checker rejected the journal because the first target lacked the required prefix. These observations describe one run pair.
