# Using Striker

[Back to the project](../README.md)

Choose the route that fits how you already work. The Linux OpenCode launcher handles the complete draft and its revision for you. Manual installation works with a host that can load a local Agent Skill and edit one private file.

## Linux OpenCode launcher

You need Python 3.10+, a configured OpenCode provider/model and a clean, trusted OpenCode profile. The published runs used OpenCode 1.19.6; the discovery check below also passes on that exact version. On 2.6.7 this launcher exits before the model call: `opencode debug skill` no longer exists, and the legacy `run --pure` flag is absent from help. Do not treat a manual skill installation as a verified replacement for the two-stage launcher. Keep your target project separate from your Striker checkout. For example, from the target project's root (Bash):

```sh
STRIKER="$(mktemp -d)"
git clone --depth 1 https://github.com/2104k0/striker.git "$STRIKER"
MODEL='your-provider/your-model'
QUESTION='Plan a cancellable import that preserves committed records. Plan only.'
python3 -B "$STRIKER/checks/draft-first/run_opencode.py" \
  --model "$MODEL" --check-only "$QUESTION"
```

Replace the example model ID before generating a plan. The check verifies which skill is visible to each phase, not write permission or model quality. Remove `--check-only` to generate. The launcher prints the private paths to stderr and writes the reviewed file to stdout only after checking the trace. Both phases set temperature to zero for that run; persistent model settings do not change.

- **Default:** ordinary Plan writes a complete answer in chat without seeing the skill. The launcher captures the final answer in `before.md`, seeds a private `answer.md` and continues that chat with Striker. The reviewer may edit the plan, not your code.
- **`--compare`:** adds a separate plain answer, `control.md`, with one extra Plan run. Start at a clean Git root. Keep output files outside it. This compares a plain answer, a complete draft and its revision; it does not produce an ordinary second *revision* of the same draft.
- **`--direct`:** the skill is visible from the start and creates the first draft itself. This is not a clean baseline; do not combine it with `--compare`.
- **`--keep-events`:** opt in only if you need private raw events for debugging. They may contain inspected source. Do not publish them.

Use a project and provider you trust. This helper restricts the host's tool permissions; it is not an operating-system sandbox. The command above does not install a global skill. An interrupted or rejected review is not a completed run. Look in stderr for the original and scratch paths. [Detailed replay instructions](../checks/draft-first/replay.md) (Russian).

## Codex or a manual OpenCode session

Copy the whole [`striker/` directory](../striker/), including its references, to **one** of these destinations:

| Scope | Destination |
| --- | --- |
| Project, Codex or OpenCode | `.agents/skills/striker/` |
| User-wide | `~/.agents/skills/striker/` |
| Project, OpenCode only | `.opencode/skills/striker/` |

Start a fresh session. In [Codex](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills), explicitly mention `$striker`; the package disables implicit invocation. In [OpenCode](https://opencode.ai/docs/skills/) explicitly ask to load the `striker` skill. In either host, supply a fresh, writable private path ending in `answer.md` outside the target repository. Do not grant the reviewer project write access.

```text
$striker Use /review/answer.md as the private plan file.
Users need to resume a large import after restarting the app. A restart
must not duplicate committed rows. Find where to store progress, specify
the first compatible release, and give a test that distinguishes resuming
from starting over. Plan only; do not change project code.
```

Replace the example path with one your host permits. In a strictly read-only session there is no completed file-backed review. If you already have an ordinary plan, save its **whole final answer** to that file and tell Striker to review that file in the same session. OpenCode 1.19.6's ordinary Plan profile forbids edits: use the launcher or a separate restricted review profile for that phase.

## Routes

| Route | Cards, including final | Use it for |
| --- | ---: | --- |
| Repository | 14 | A sizable change in code the model can inspect. This is the route the launcher verifies. |
| Full | 6–18 | An open-ended plan with interdependent choices. |
| Decision | 5 | A bounded choice with known dependencies. |
| Compact | 3 | One decisive check on a small, reversible change. |

The repository route checks where the change enters the code, who owns the state, whether the proposed inputs exist, the strongest alternative, the hardest operation, failure and resource limits, a test that distinguishes a wrong implementation, and how to ship safely. Relevant corrections go into the current plan; correct passages need not change. The final deliverable is the plan, not a list of cards read. See the [skill](../striker/SKILL.md) and [repository route entry](../striker/references/repository/01-path.md).

## Verification and past results

The optional [journal checker](../striker/references/journal.md) checks the structure of a separate private log. It is not required in one-file mode and does not establish that the model was right. From a full checkout, run these offline checks:

```sh
python3 -B checks/check_routes.py striker
python3 -B -m unittest discover -s checks -p test_review.py
```

For the historical benchmark replay, use a checkout with the full Git history, as documented in the [scorecard](../checks/README.md). [English figures and CSVs](../checks/figures/README.md) separate the original, longer-timeout and fresh-project series. The [same-draft experiments](../checks/focus/README.md) cover rejected alternatives to the current route. [Earlier full-route and host checks](../checks/quality/early-checks.md) used different versions; do not pool them with the current results.
