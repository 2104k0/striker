# Striker

**Plan the next move, test the strongest alternative and decide what would change your mind.**

Striker is an Agent Skill for Codex and OpenCode. One model checks an engineering decision against evidence. For architecture work in an existing repository, it builds the plan while tracing the real implementation. The aim is better decisions: what to do next, what to defer and what to do if the first test fails or proves inconclusive. It uses the host model and requires no additional API key, model or background agent. It does not change model settings or grant permission to implement a plan.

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
| `repository` | 14 | Default for an architectural change, large feature, redesign or migration in code the agent can inspect. |
| `full` | 6–18 | Other architecture, open-ended planning, interdependent decisions and complex implementation. |
| `decision` | 5 | A bounded choice with known dependencies, or an explicit request for this route. |
| `compact` | 3 | One decisive check on a small, reversible task. |

Let the skill choose, or explicitly name the route. A short deadline does not make an architectural decision simple.

### Working in a repository

In OpenCode Plan, open the target checkout, start a new chat and ask:

```text
Вызови навык striker. Хочу добавить отмену уже запущенного импорта
без потери подтверждённых данных. Составь инженерный план реализации
в текущем репозитории. Код пока не меняй.
```

[Start with one operation](striker/references/repository/01-path.md), not a directory survey. The thirteen linked cards develop three small pieces of evidence: how the code runs today, the proposed replacement and a test that can tell them apart. Each card asks for a separate turn; the model chooses the code to inspect, not a workflow server.

Carry one case through three checkpoints: the actual constraint, the operation that replaces it, and an independent regression. When a host and the request allow progress, the model can share a short factual finding at these points. The final plan still stands alone.

Follow secondary inputs to their real producers. Compare two updates around a change in shared state. Ask who owns each effect, which old computation must stop, and whether a convenient summary is enough to drive the next step. Work through the most difficult operation the user requested. Try a failure at the handoff, check the resource bound and show how the new path and old clients can coexist. Before the final review, [try to execute the proposed solution on paper](striker/references/repository/11-closure.md). A balance over several unknowns can be true without giving a way to compute them. A transfer can look complete while the last concurrent change is still missing. The final card asks for a working design that resolves the relevant case.

Use the default when you want an engineering plan. Request `full` explicitly for the broader generic route, or `decision` for one bounded choice. To audit what happened, inspect successful card reads **and** the intervening source checks; opening every file is not proof of good work. The [local OpenCode trace checker](checks/architecture/check_session.py) reports both. Use the same version throughout an in-progress review: the route checker rejects missing steps after a chain changes.

### Broader planning

**A two-day plan can still require the full review.** On `full` the model checks the framing, then follows the relevant directions in order. A plan with feasibility constraints, live alternatives and long-term consequences should use all four:

1. **Framing:** What decision is due now? What needs evidence before committing?
2. **Viability:** What actually causes the problem? Can the proposed test distinguish success from a misleading proxy? Do the independent limits and deadlines hold?
3. **Tradeoffs:** Compare the strongest feasible rival under the same constraints. What would reverse the choice?
4. **Evolution:** Can existing data, clients and operations survive the change and a rollback?
5. **Final review:** Run the revised plan as one person would carry it out. Trace failure or an inconclusive result through the remaining work, then remove contradictions and redundant notes.

The user gets the answer, not the journal. In a read-only planning session, Striker uses the same checks in context; there is no durable journal to lint or resume. With two permitted scratch files, `answer.md` holds only the public draft and `review-log.md` holds the route and findings. Keep these out of project changes.

## Verification

The optional Python 3 helper only reads files. It also checks the expected length of each chain so a missing link cannot silently shorten a review. After an append, `--next` checks the recorded prefix, latest excerpt and current qualifications against the draft. It prints the next relative card path or `complete`; on a malformed record it exits with code 2 instead of advancing. `--answer` requires a completed journal. Protocol 4 adds `repository` and requires every condition to be explicitly closed again at final review. [File-mode instructions](striker/references/journal.md) include its header. Protocols 1–3 remain readable; older routes use protocol 3 for new journals.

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

In isolated Linux projects, Codex CLI (`skills/list`) and OpenCode 1.19.6 (`debug skill`) discovered both project and user installs. OpenCode Plan used its real `skill` and `read` tools with a scripted local provider: five cards on the earlier decision route, all 18 on the full route at `1dc3336` and `8e2f302`. Codex discovery was checked with 0.177.4 on the earlier package and 0.172.0-alpha.2 on `1dc3336` and `8e2f302`. This checks file access, not model judgment. A separate `codex exec` test could not start a session because of a host socket-directory permission error.

## What testing found

Compare [six finished plans, a blind assessment and the exact prompts](checks/quality/README.md) (Russian). One DeepSeek draft per task was reviewed independently with the original and revised **full** routes. The assessed revision is `1dc3336`. Subsequent changes to guard against false cutoffs and inconsistent plans are not part of those scores. The tests cover a local AI assistant and the next two days of work on a Rust game editor. The outcomes are examples, not a universal model ranking.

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
