# Install Striker

## One command: Codex and OpenCode

With Node.js 18 or newer:

```sh
npx --yes --package "github:2104k0/striker#v0.1.1" striker-install
```

Or download [`striker-installer.zip`](https://github.com/2104k0/striker/releases/latest/download/striker-installer.zip), extract it, and double-click `INSTALL.cmd` on Windows, or run `./install.sh` on Linux/macOS. The bundled offline installer also requires Node.js 18+, but does not need network access.

The default installation uses `~/.agents/skills/striker/`, which both Codex and OpenCode discover. It also installs an OpenCode `striker` command in the normal user command directory. Run `/striker <your task>` in OpenCode or `$striker <your task>` in Codex. The explicit `@striker` skill mention also works in OpenCode V2. The command keeps your model, agent and permissions; it asks the host to load the skill and passes your own task. Start a fresh session after installing or updating. Verify any duplicate-skill warning instead of installing over other configurations.

To install only in the current repository, or use another Agent Skills-compatible harness:

```sh
npx --yes --package "github:2104k0/striker#v0.1.1" striker-install --project
npx --yes --package "github:2104k0/striker#v0.1.1" striker-install --skills-dir /path/to/skills
```

`--no-opencode-command` installs only the skill. Re-running the same pinned command is idempotent and verifies its installed files. A recognized managed copy is backed up before updating. An unrelated or unrecognized existing skill or command is not overwritten; investigate the path and use `--adopt-existing` only when you intend to replace that existing skill (it is backed up). An unrelated command must be resolved separately; `--no-opencode-command` avoids touching it. The installer does not change host configuration, request administrative rights, or alter model settings.

## Other Agent Skills-compatible hosts

Use the explicit `--skills-dir` option above for a folder your harness discovers, or use the standard open-source `skills` CLI to select other supported agents. For example:

```sh
npx --yes skills@1.12.2 add https://github.com/2104k0/striker/tree/v0.1.1/striker --skill striker
```

This path installs the portable skill, not the OpenCode slash-command adapter. A harness must support Agent Skills discovery or accept the skill's content; arbitrary incompatible hosts cannot be made to support native invocation automatically. The ordinary-chat fallback below does not depend on either installer.

## Manual installation (no Node.js needed)

Download and extract [`striker-skill.zip`](https://github.com/2104k0/striker/releases/latest/download/striker-skill.zip). Copy the complete `striker/` directory, including `references/`, `agents/` and `scripts/`, into one location:

| Scope | Final `SKILL.md` location |
| --- | --- |
| Current project (Codex / OpenCode) | `.agents/skills/striker/SKILL.md` |
| User (Codex / OpenCode) | `~/.agents/skills/striker/SKILL.md` |
| Current OpenCode project only | `.opencode/skills/striker/SKILL.md` |
| OpenCode user only | `~/.config/opencode/skills/striker/SKILL.md` |

On Windows, `~` means your user home directory. Do not copy only `SKILL.md` or nest it as `striker/striker/`. Avoid duplicate installations. Manual OpenCode use: `@striker` in V2, or ask older releases to load Striker. Codex use: `$striker`. The `/striker` wrapper is installed by the one-command installer.

Official host guidance: [Codex agent skills](https://developers.openai.com/codex/skills/), [OpenCode skills](https://opencode.ai/docs/skills/) and [commands](https://opencode.ai/docs/commands).

## Ordinary chat (no skill installer)

First request a complete ordinary plan, without giving the cards. Then attach the [`striker-chat-packet.md`](https://github.com/2104k0/striker/releases/latest/download/striker-chat-packet.md) release asset and ask the same session to apply the linked repository checks sequentially to the maintained plan. The card packet is also in [this repository](chat-packet.md). Supply relevant source files if the host cannot read the repository. Without source or tool access, qualify unverified claims; do not call the review mechanically verified.

## Optional OpenCode two-stage launcher (Linux)

Download/clone the full repository. The optional helper runs the ordinary Plan stage before exposing Striker, then continues the same chat with the saved answer using your configured provider/model:

```sh
python3 -B /path/to/striker/checks/draft-first/run_opencode.py \
  --model "$PROVIDER_MODEL" \
  'Plan resumable imports in this repository. Do not change code.'
```

See the [version-dependent launcher setup and limitations](../checks/draft-first/replay.md). The one-command installer, slash command and ordinary skill invocation do not require this separate helper.

## Verify a release

Compare its SHA-256 with `SHA256SUMS.txt` from the same release. The installer verifies its bundled file inventory before and after the install. If Python 3 is available, the optional installed-skill checker validates the linked routes:

```sh
python -B <skill-location>/striker/scripts/review.py --routes
```

This confirms the files and card chain, not model reasoning quality. Start a fresh review after an update rather than mixing skill versions in one session.
