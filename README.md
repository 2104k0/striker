# Striker

**An evidence-driven planning skill for software engineering.**

Striker improves a complete engineering plan before implementation. Describe the software, desired outcome, constraints and acceptance criteria; the host model drafts a plan, checks it against the actual project one card at a time, and repairs unsupported decisions.

[**Download Striker (ZIP)**](https://github.com/2104k0/striker/releases/latest/download/striker-skill.zip) · [Releases](https://github.com/2104k0/striker/releases/latest) · [Chat-only packet](https://github.com/2104k0/striker/releases/latest/download/striker-chat-packet.md)

## Quick start

1. Download and extract `striker-skill.zip`. It contains the complete `striker/` skill directory.
2. Copy that directory to **one** location:
   - **Codex / OpenCode project:** `.agents/skills/striker/`
   - **Codex / OpenCode user:** `~/.agents/skills/striker/`
   - **OpenCode project only:** `.opencode/skills/striker/`
3. Open a new session in your project and invoke **`$striker`** in Codex or **`@striker`** in OpenCode V2 (older versions: ask the agent to load Striker).

```text
$striker Plan resumable imports without losing acknowledged records.
Inspect this repository, compare feasible designs, and give acceptance tests.
Do not change code.
```

[Installation, chat-only use, and optional OpenCode launcher](docs/install.md).
No additional model, API key, or subagent required. Planning does not authorize implementation.

## Review protocol

![Striker repository route: sequential evidence checks, decision branches, persisted answer, final review](checks/research/2026-12-24/figures/workflow.svg)

The repository route runs 13 linked checks and a final review. Full, decision and compact routes serve other task sizes. Each check challenges a consequential claim against the real implementation or an independent rule, changes the mechanism and acceptance test when justified, and preserves correct decisions. Missing evidence is qualified, not invented.

## Evidence

![Measured implementation examples: plugin compatibility, redundant work detection, and linked-list traversal](checks/research/2026-12-24/figures/evidence.svg)

Actual repository implementation handoffs, including negative outcomes and rejected candidates. Not a universal accuracy estimate.

- [Engineering experiments and reproducible artifacts](checks/research/2026-12-24/README.md)
- [Six-pair stability study and regression diagnostics](checks/research/2026-12-24/stability/README.md) (experimental focused-closure pass is **not** enabled by default).
- [Historical benchmarks](checks/README.md)

## Validate

```sh
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
```

The optional journal checker validates the recorded route, not semantic truth. Striker does not guarantee a correct answer or change model settings.
