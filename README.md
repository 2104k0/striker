# Striker

**A planning skill for software engineering.**

Striker improves a complete engineering plan before implementation begins. Describe the software, the outcome you want, the constraints, and what success looks like. The host model produces an ordinary plan, checks it against the real project one card at a time, and repairs the plan where the evidence demands it.

![Complete draft, source-grounded cards, corrected plan, implementation acceptance](checks/research/2026-12-24/figures/workflow.svg)

No second model, additional API key, or background agent is required. Striker does not implement a plan without authorization, change model settings, or guarantee a correct answer.

## Use it

Copy the entire [striker/](striker/) folder into one skill directory:

- Project (Codex / OpenCode): `.agents/skills/striker/`
- User: `~/.agents/skills/striker/`
- OpenCode project only: `.opencode/skills/striker/`

Start a fresh session in your project and explicitly invoke `$striker` in Codex or ask OpenCode to load the Striker skill. Give the model read access to the project and one permitted private temporary `answer.md` outside it. Avoid duplicate skill installations.

```text
$striker Use the authorized temporary plan file /review/answer.md.
I want to add resumable imports without losing acknowledged records.
Inspect this repository, compare feasible designs, and produce an
implementable plan with independent acceptance tests. Do not change code.
```

**Ordinary chat:** first finish the complete ordinary plan, then provide the [14-card chat packet](docs/chat-packet.md). Use the same session and edit the maintained text. If source or tools are unavailable, qualify those checks; do not claim a file-backed review.

**OpenCode CLI (Linux):** the optional two-stage launcher runs ordinary Plan before exposing Striker, then continues the same chat with the saved answer. It uses your configured provider/model.

```sh
python3 -B /path/to/striker/checks/draft-first/run_opencode.py \
  --model "$PROVIDER_MODEL" \
  'Plan resumable imports in this repository. Do not change code.'
```

[Setup, permissions, two-stage capture and comparison mode](checks/draft-first/replay.md).

## What the cards check

- **Repository:** 13 linked engineering checks + final review. Actual entry, ownership, independent invariants, competing design, contracts, implementation, failures, resources, discriminating tests and delivery.
- **Full:** select relevant framing, viability, tradeoff and evolution directions; final review.
- **Decision:** four linked checks + final, for a bounded choice.
- **Compact:** two decisive checks + final, for a small reversible task.

The [repository route](striker/references/repository/01-path.md) starts after the ordinary plan is complete. A card must try to disprove a consequential claim, not merely restate it. If a change is justified, update its mechanism and the acceptance check that would reject the wrong implementation. If nothing needs changing, keep the correct plan. The [resource card](striker/references/repository/07-resources.md) explicitly tests whether the dominant work is necessary and compares a source-grounded alternative.

## Evidence

![Implementation checks: plugin compatibility, redundant work detection, and linked-list traversal](checks/research/2026-12-24/figures/evidence.svg)

These are measured examples from real repository implementation handoffs, not a universal benchmark score. The full results include ties, rejected candidates, posthoc mutation checks, and incomplete verifications.

- [Latest experiments, exact source pins, and reproducible test artifacts](checks/research/2026-12-24/README.md)
- [Earlier six-project scorecards and CLI experiments](checks/README.md)
- [Original benchmark figures and data](checks/figures/README.md)

## Validate

```sh
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
```

The optional [journal checker](striker/references/journal.md) verifies route and record structure, not truth. In one-file or chat mode the journal is unnecessary. Use the same version throughout a review and distinguish tested evidence from planned checks.
