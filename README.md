# Striker

**Plan the next move, test the strongest alternative and decide what would change your mind.**

Striker is an Agent Skill for Codex and OpenCode. One model checks an engineering decision against evidence. It starts with the complete answer you would otherwise receive, saves it outside the project, and edits that draft against the real implementation one card at a time. The aim is better decisions: what to do next, what to defer and what to do if the first test fails or proves inconclusive. It uses the host model and requires no additional API key, model or background agent. The skill itself does not change model settings or grant permission to implement a plan. The optional CLI launcher sets temperature 0 for both phases of this run, without modifying persistent settings.

> **Beta.** The checker verifies structure, not truth. One model can repeat its own mistake. Judge a review by the evidence that changed or sustained the decision, not the number of cards.

## Try it

**OpenCode CLI on Linux:** from the target project's root, point this command at a separate checkout of this branch. Use a configured model and a clean, trusted OpenCode profile. No permanent skill installation or second model is required.

```sh
python3 -B /path/to/striker/checks/draft-first/run_opencode.py \
  --model "$PROVIDER_MODEL" \
  'Хочу добавить возобновление прерванного импорта. Составь инженерный план в этом проекте. Код не меняй.'
```

Set `PROVIDER_MODEL` to your own OpenCode provider/model ID. The [launcher](checks/draft-first/run_opencode.py) runs ordinary Plan first, saves the complete final answer (not earlier progress messages), makes the local skill available for the review, and continues the same chat. It prints private paths for both versions and returns the saved file on stdout after checking the trace. Add `--check-only` to check discovery without requesting a plan, or `--direct` for one request where the skill itself creates the initial file. Only the two-stage mode keeps Striker invisible to the initial planner. The launcher checks the 14-card repository route only. It reports source lookups separately: opening all the cards does not prove that the plan is correct.

For a side-by-side trial, add [`--compare`](checks/draft-first/replay.md#три-текста-для-своей-задачи) from a clean Git root. It spends **one more Plan run** on a separate ordinary answer (`control.md`), keeps the initial draft (`before.md`) and returns its revision (`answer.md`). Do not combine with `--direct`.

This sends the request and inspected source to **your configured model**. The second pass can be expensive. The helper supplies per-process permissions, not an OS sandbox. Use trusted checkouts and settings; do not put credentials in the question. See [setup, restrictions and manual workflow](checks/draft-first/replay.md).

### Manual installation

Copy the entire [`striker/`](striker/) directory, not just `SKILL.md`, to **one** location:

- `.agents/skills/striker/` for a project shared between Codex and OpenCode;
- `~/.agents/skills/striker/` for a user-wide install;
- `.opencode/skills/striker/` for OpenCode only in a project.

Avoid duplicate copies. Start a fresh session in the project. In [Codex](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills), explicitly mention `$striker`. This package disables implicit invocation in Codex. In [OpenCode](https://opencode.ai/docs/skills/), explicitly ask the agent to load the `striker` skill; give it read access and permission to edit only a private scratch file named `answer.md` outside the project. Set up that file or pass a fresh permitted path as described below. Replace `/review/answer.md` in the examples with your own permitted scratch path. OpenCode has its own discovery and permission rules.

```text
$striker Use the authorized temporary file /review/answer.md.
I have three days to fix frame stalls in a Rust engine. Should I change
the ECS, split rendering onto another thread, or try something smaller?
I need a working build every evening. Plan only.
```

```text
Вызови навык striker. Временный файл плана: /review/answer.md.
За три дня нужно убрать рывки камеры, сохранив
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

For an engineering plan, give OpenCode a new private scratch directory **outside** the checkout. The model only needs to edit one file there. Pass its exact path, not a broad write grant. Example for an isolated review profile with the directory mounted at `/review`:

```text
Вызови навык striker. Временный файл плана: /review/answer.md.
Хочу добавить отмену уже запущенного импорта без потери подтверждённых
данных. Составь инженерный план реализации в текущем репозитории.
Код пока не меняй.
```

**Already using OpenCode Plan?** In 1.19.6, the standard Plan reminder forbids edits even when an edit tool is visible. Let Plan finish the **whole** answer. Save that public text in a new private `answer.md`, then continue the same session in a restricted review profile with this prompt:

```text
Вызови навык striker. Готовый план из предыдущего ответа сохранён в
/review/answer.md. Проверь его карточками и внеси правки только в этот
файл. Код проекта не меняй. Покажи итоговый план.
```

[Exact CLI procedure, scratch permissions and optional capture helper](checks/draft-first/replay.md). The measured two-stage setup makes Striker available only **after** the ordinary answer finishes. This is stronger isolation than asking the model to ignore a skill it already knows about. The capture helper does not open cards or generate text.

The first card is a review of an existing plan, never the start of the design. Thirteen fixed [repository cards](striker/references/repository/01-path.md) and a final check follow in order. Each card has its own tool turn. Improve relevant passages in place, keep valid decisions, repair dependent examples and tests, then [walk through the hardest operation](striker/references/repository/11-closure.md) using only the inputs the plan actually provides. An aggregate may not determine individual outcomes. A handoff can look complete while missing the final concurrent change. The answer should specify the mechanism and a test that would expose a wrong implementation, not just warn about a risk.

Use the default for code-backed plans. Request `full` for broader generic planning or `decision` for a bounded choice. Use the same version throughout a review: the route checker rejects reordering, truncation or expansion of the repository chain.

### Broader planning

**A two-day plan can still require the full review.** On `full` the model checks the framing, then follows the relevant directions in order. A plan with feasibility constraints, live alternatives and long-term consequences should use all four:

1. **Framing:** What decision is due now? What needs evidence before committing?
2. **Viability:** What actually causes the problem? Can the proposed test distinguish success from a misleading proxy? Do the independent limits and deadlines hold?
3. **Tradeoffs:** Compare the strongest feasible rival under the same constraints. What would reverse the choice?
4. **Evolution:** Can existing data, clients and operations survive the change and a rollback?
5. **Final review:** Run the revised plan as one person would carry it out. Trace failure or an inconclusive result through the remaining work, then remove contradictions and redundant notes.

The user gets the answer, not the journal. In one-file mode the only working file is `answer.md`. A separate `review-log.md` is optional when two private files are permitted. Neither belongs in the project. In a strictly read-only session do not claim a saved or completed file-backed review; a complete existing draft may be reviewed in context only on explicit request.

## Verification

The optional journal checker only reads files. It is not required in one-file mode. It also checks the expected length of each chain so a missing link cannot silently shorten a review. After an append, `--next` checks the recorded prefix, latest excerpt and current qualifications against the draft. It prints the next relative card path or `complete`; on a malformed record it exits with code 2 instead of advancing. `--answer` requires a completed journal. Protocol 4 adds `repository` and requires every condition to be explicitly closed again at final review. [File-mode instructions](striker/references/journal.md) include its header. Protocols 1–3 remain readable; older routes use protocol 3 for new journals.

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

[Benchmark figures and reproducible data](checks/figures/README.md): project scores, engineering criteria, reviewer agreement and per-phase token cost.

![Striker benchmark: project scores against plain DeepSeek and the saved initial draft](checks/figures/quality.svg)

**Start with [the six-project scorecard](checks/README.md)** (Russian). It separates an independent plain Plan answer C, a second clean complete draft D and the file R revised by Striker. Two fresh projects used the [actual Linux CLI](checks/transfer/README.md) on a frozen package, with criteria and versions set before generating any answers. **Neither the initial nor the new series establishes a general gain.**

In the two new comparisons with a final file, the scores were **11.00 / 12.17 / 13.67 out of 20** for C / D / R. The observed change after the second pass was 1.50 points, of which 0.50 came from the six engineering-mechanism checks. D+R used 4.86 times the recorded tokens of C, including cache reads. One control request had no usage record. Only **one of four** CLI invocations passed the preregistered end-to-end check: Pillow passed, the other finished file (pytest) lacked a full readback after the last edits, and both second reviews were interrupted. [Texts, measurements and omissions](checks/transfer/tables.md) · [Reproducible counterexamples](checks/transfer/diagnostics.md).

In the [first draft-first series](checks/draft-first/README.md), all four completed revisions improved on their own drafts, but the three projects with comparisons averaged **11.31/20 vs 11.47** for independent plain answers. JSBSim improved and Open WebUI regressed. See the [original answers](checks/draft-first/tables.md), [ordinary second-pass comparisons](checks/draft-first/results.md) and [code probes](checks/draft-first/contracts.md).

[Same-draft testing](checks/focus/README.md) kept v11. v13 improved the overall score but lost on the engineering criteria. [v14](checks/focus/results14.md) and [v16](checks/focus/results16.md) lost to v11. [v15](checks/focus/gap15.md) had no complete pairs because the environment stopped twice. [Earlier exploratory work](checks/architecture/README.md) used a different workflow and does not describe the current package.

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
