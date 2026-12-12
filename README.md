# Striker

**A second pass on an engineering decision, by the same model.**

Striker is an Agent Skill for Codex and OpenCode. It starts with a usable draft, tests the assumptions that could change the answer and returns the revised result. It needs no external model, API key or background agent. It does not change model settings or grant permission to implement a plan.

> **Beta.** The checker verifies structure, not truth. One model can repeat its own mistake. Judge a review by the evidence that changed or sustained the decision, not the number of cards.

## Try it

Copy the entire [`striker/`](striker/) directory, not just `SKILL.md`, to **one** location:

- `.agents/skills/striker/` for a project shared between Codex and OpenCode;
- `~/.agents/skills/striker/` for a user-wide install;
- `.opencode/skills/striker/` for OpenCode only in a project.

Avoid duplicate copies. Start a fresh session in the project. In [Codex](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills), explicitly mention `$striker`. This package disables implicit invocation in Codex. In [OpenCode](https://opencode.ai/docs/skills/), explicitly ask the agent to load the `striker` skill; make sure its skill and read permissions allow it. OpenCode has its own discovery and permission rules.

```text
$striker I have three days to fix frame stalls in a Rust engine. Should I change
the ECS, split rendering onto another thread, or try something smaller?
I need a working build every evening. Plan only.
```

```text
Вызови навык striker. За три дня нужно убрать рывки камеры, сохранив
совместимость старых сцен. Что проверить первым, когда сменить подход
и что должно работать к концу каждого дня? Пока без изменений кода.
```

## What gets reviewed?

| Route | Cards including final | Choose it for |
| --- | ---: | --- |
| `decision` | 5 | An architecture choice, roadmap or next few days of work under constraints. |
| `full` | 6–18 | An audit, complex implementation, or detailed verification of a consequential commitment. |
| `compact` | 3 | One decisive check on a small, reversible task. |

Let the skill choose, or name the route in the prompt. Additional full directions may be added when a new risk appears. On `decision` the model checks:

1. **Starting point:** Which decision is due now? What is measured, what is assumed, and what must not break?
2. **Strongest rival:** Does a smaller change win under the same constraints? Which input would reverse the choice?
3. **Discriminating check:** What observation separates the explanations? What if the test fails or remains inconclusive?
4. **Sequence:** Can one person actually finish the steps, integration and verification? What is cut if the first step runs late?
5. **Final review:** Does the complete answer still work under the failure case?

The user gets the answer, not the journal. In a read-only planning session, Striker uses the same checks in context; there is no durable journal to lint or resume. With two permitted scratch files, `answer.md` holds only the public draft and `review-log.md` holds the route and findings. Keep these out of project changes.

## Verification

The optional Python 3 helper only reads files. After an append, `--next` checks the recorded prefix, latest excerpt and current qualifications against the draft. It prints the next relative card path or `complete`; on a malformed record it exits with code 2 instead of advancing. `--answer` requires a completed journal. Protocol 3 adds `decision`; old protocol 1 and 2 journals remain readable.

```sh
python striker/scripts/review.py --next path/to/answer.md
python striker/scripts/review.py --answer path/to/answer.md
```

Run the repository checks from its root:

```sh
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
```

Use the [decision scenarios and grading criteria](checks/decisions.md) for behavioral checks, and the [research and implementation scenarios](checks/scenarios.md) for the existing routes. A well-formed log alone cannot prove card order in the tool trace, the quality of an experiment or agreement with the actual final reply.

## Host checks

In isolated Linux projects, Codex CLI 0.177.4 (`skills/list`) and OpenCode 1.19.6 (`debug skill`) discovered both project and user installs. OpenCode Plan loaded the skill and all five decision cards through its real tools with a scripted local model. This checks file access, not model judgment. A separate `codex exec` test could not start a session because of a host socket-directory permission error.

## What testing found

In [synthetic planning trials](checks/decisions.md), a model could follow all five card reads yet still invent a threshold, round in the wrong direction or schedule work outside the available time. Those errors informed the checks above. This is a review aid, not evidence that every reviewed answer beats a baseline.

## Earlier Luna High evaluation (before the decision route)

One paired dry run in fresh Codex chats used the same synthetic job-registry migration. Both ran GPT-6 Luna at High reasoning effort. One chat also received instructions to use Striker's full route.

| Measured result | Baseline | Striker full |
| --- | ---: | ---: |
| Time to complete | 1 min 32 s | 10 min 04 s |
| Reasoning tokens | 3,432 | 13,696 |

Both answers deferred cutover, correctly found that the retry queue could stretch rollback from seven minutes to seven minutes 45 seconds, and computed that 99 independent job families would be needed at zero errors.

Both misread the capacity schedule of an alternative. It had a constant 650 credits/s until cutover, giving a 78-minute cutover at the normal load. The baseline described the schedule as identical to another candidate's. Striker gave incorrect detailed timings based on a capacity drop the prompt did not specify.

Striker made the crash-before-conflict-commit state and the cutover reconciliation checks more explicit. It opened 18 distinct review cards and recorded four corrections. Its final response matched the saved draft. The optional checker rejected the journal because the first target lacked the required prefix. These observations describe one run pair.
