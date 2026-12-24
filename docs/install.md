# Install Striker

## Codex and OpenCode

1. Download [`striker-skill.zip`](https://github.com/2104k0/striker/releases/latest/download/striker-skill.zip) from the [latest release](https://github.com/2104k0/striker/releases/latest) and extract it. Keep the entire `striker/` directory, including `references/`, `agents/` and `scripts/`.
2. Copy it into **one** supported skill directory (create the parent directories if necessary):

| Scope | Final `SKILL.md` location |
| --- | --- |
| Current project (Codex / OpenCode) | `.agents/skills/striker/SKILL.md` |
| User (Codex / OpenCode) | `~/.agents/skills/striker/SKILL.md` |
| Current OpenCode project only | `.opencode/skills/striker/SKILL.md` |
| OpenCode user only | `~/.config/opencode/skills/striker/SKILL.md` |

On Windows, `~` means your user home directory. Do not copy only `SKILL.md` or nest the folder as `striker/striker/`. Avoid duplicate installations. To update, replace the previous skill directory as a whole; retain a backup if you edited it locally.

3. Start a fresh session in your repository. For Codex use `$striker`; for OpenCode V2 use `@striker` (on older OpenCode, say “load the Striker skill”). Provide the task, goals, constraints, success criteria and permission to inspect the relevant code without implementing it when a plan is desired.

```text
@striker Plan resumable imports without losing acknowledged records.
Inspect the repository and give an implementable plan with acceptance tests.
Do not change code.
```

Striker can use one permitted private temporary `answer.md` outside the project. Give it a known writable path if available; the in-context fallback works when file writing is unavailable. The project is not edited when you ask only for a plan. Allow the host's built-in skill loading permission as needed; Striker never changes permissions itself.

Official host guidance: [Codex agent skills](https://developers.openai.com/codex/skills/), [OpenCode skills](https://opencode.ai/docs/skills/).

## Ordinary chat (no skill installer)

First request a complete ordinary plan, without giving the cards. Then attach the [`striker-chat-packet.md`](https://github.com/2104k0/striker/releases/latest/download/striker-chat-packet.md) release asset and ask the same session to apply the linked repository checks sequentially to the maintained plan. The card packet is also in [this repository](chat-packet.md). Supply relevant source files if the host cannot read the repository. Without source or tool access, qualify unverified claims; do not call the review mechanically verified.

## Optional OpenCode two-stage launcher (Linux)

Download or clone the full repository instead of the skill ZIP. The optional helper runs the ordinary Plan stage before exposing Striker, then continues the same chat with the saved answer. It uses your existing configured model/provider.

```sh
python3 -B /path/to/striker/checks/draft-first/run_opencode.py \
  --model "$PROVIDER_MODEL" \
  'Plan resumable imports in this repository. Do not change code.'
```

See the [launcher setup and version-dependent limitations](../checks/draft-first/replay.md). Manual installation does not require this launcher, Python, or another API key. Python is optional for verifying the recorded route.

## Verify a downloaded archive

Compare its SHA-256 with `SHA256SUMS.txt` from the same release. If Python 3 is available, the optional installed-skill checker can validate the linked routes:

```sh
python -B <skill-location>/striker/scripts/review.py --routes
```

This confirms the skill files and card chain, not model reasoning quality. Start a fresh review after an update rather than mixing skill versions in one session.
