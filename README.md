# Striker

**Self-review for engineering work, one concrete check at a time.**

Striker is an Agent Skill for technical answers, plans, and implementation results. The same model writes a draft, tests it against the relevant evidence and failure cases, then delivers the reviewed result.

Use it when a missed constraint could change a decision. For example, an on-time migration may still lose an acknowledged write during rollback. Striker asks the model to trace that write through the failure and check what the reader can actually recover.

> **Beta.** The review routes and journal format have automated tests. The quality gain varies with the task and model.

## Quick start

1. Copy the entire [`striker/`](striker/) folder into your Codex skills directory. The entry point is `$HOME/.agents/skills/striker/SKILL.md` for a user-wide install or `.agents/skills/striker/SKILL.md` for a project install. [Codex skill documentation](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)
2. Select `$striker` in your prompt and give it the task.

```text
$striker Review this migration plan. Identify what would block cutover and walk through a failed rollback.
```

For another agent host, load [`striker/SKILL.md`](striker/SKILL.md) with its [`references/`](striker/references/) available. The host needs to return one named card at a time and let the agent write two scratch text files.

## How the review works

1. The agent saves a usable draft to `answer.md`.
2. It opens one card, challenges a specific part of the draft, and records the finding in `review-log.md` before reading the next card. It edits the draft when the finding warrants a change.
3. The final card walks a consequential scenario across the answer. The agent delivers the reviewed public text.

| Route | Cards | When it fits |
| --- | ---: | --- |
| Compact | 3 | One decisive check on a small, reversible task. |
| Full | Up to 18 | Several interacting decisions, hard constraints, or difficult verification. |

Full reviews can take substantially longer. Striker uses one model in the current session and needs only file access for its core protocol.

## Verification

The optional checker validates a completed journal's structure and coverage with Python 3.

```sh
python striker/scripts/review.py --answer path/to/answer.md
```

Run the repository checks from its root.

```sh
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
```

The [manual scenarios](checks/scenarios.md) use [synthetic data](checks/profiles.json) to exercise answer quality and review order.

## Luna High evaluation

One paired dry run in fresh Codex chats used the same synthetic job-registry migration. Both ran GPT-6 Luna at High reasoning effort. One chat also received instructions to use Striker's full route.

| Measured result | Baseline | Striker full |
| --- | ---: | ---: |
| Time to complete | 1 min 32 s | 10 min 04 s |
| Reasoning tokens | 3,432 | 13,696 |

Both answers deferred cutover, correctly found that the retry queue could stretch rollback from seven minutes to seven minutes 45 seconds, and computed that 99 independent job families would be needed at zero errors.

Both misread the capacity schedule of an alternative. It had a constant 650 credits/s until cutover, giving a 78-minute cutover at the normal load. The baseline described the schedule as identical to another candidate's. Striker gave incorrect detailed timings based on a capacity drop the prompt did not specify.

Striker made the crash-before-conflict-commit state and the cutover reconciliation checks more explicit. It opened 18 distinct review cards and recorded four corrections. Its final response matched the saved draft. The optional checker rejected the journal because the first target lacked the required prefix. These observations describe one run pair.
