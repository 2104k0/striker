# Striker

**An evidence-driven planning skill for software engineering.**

Striker improves a complete engineering plan before implementation. Describe the software, desired outcome, constraints and acceptance criteria; the host model drafts a plan, checks it against the actual project one card at a time, and repairs unsupported decisions.

## Install in one command

With Node.js 18+ installed, run:

```sh
npx --yes --package "github:2104k0/striker#v0.1.1" striker-install
```

Works with Codex and OpenCode in one shared skill location and adds the OpenCode command. Or [**download the installer ZIP**](https://github.com/2104k0/striker/releases/latest/download/striker-installer.zip), extract and double-click `INSTALL.cmd` on Windows, or run `./install.sh` on Linux/macOS.

- **OpenCode:** `/striker Plan resumable imports without losing acknowledged records. Do not write code.`
- **Codex:** `$striker Plan resumable imports without losing acknowledged records. Do not write code.`

No Node? [Download the skill ZIP](https://github.com/2104k0/striker/releases/latest/download/striker-skill.zip), copy its complete `striker/` folder to `~/.agents/skills/`, then start a fresh session. [Other harnesses, project scope, updates and chat-only use](docs/install.md) · [Releases](https://github.com/2104k0/striker/releases/latest).

Striker needs no additional model, API key, or mandatory subagent. Planning does not authorize implementation.

## Review protocol

![Striker repository route: sequential evidence checks, decision branches, persisted answer, final review](checks/research/2026-12-24/figures/workflow.svg)

The repository route runs 13 linked checks and a final review. Full, decision and compact routes serve other task sizes. Each check challenges a consequential claim against the real implementation or an independent rule, changes the mechanism and acceptance test when justified, and preserves correct decisions. Missing evidence is qualified, not invented.

## Evidence

![Measured implementation examples: plugin compatibility, redundant work detection, and linked-list traversal](checks/research/2026-12-24/figures/evidence.svg)

Actual repository implementation handoffs, including negative outcomes and rejected candidates. Not a universal accuracy estimate.

- [Engineering experiments and reproducible artifacts](checks/research/2026-12-24/README.md)
- [Stability study and regression diagnostics](checks/research/2026-12-24/stability/README.md) (experimental focused-closure pass is **not** enabled by default).
- [Historical benchmarks](checks/README.md)

## Validate

```sh
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
node --test checks/test_install.mjs
```

The optional journal checker validates the recorded route, not semantic truth. Striker does not guarantee a correct answer or change model settings.
