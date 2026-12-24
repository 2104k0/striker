# Installer and native host verification (v0.1.1)

The installer is independent of model/provider credentials. The shipped planning card files are unchanged; only Codex UI metadata, packaging and explicit invocation adapters are updated.

## Reproduction

```sh
node install/generate-manifest.mjs --check
node --test checks/test_install.mjs
python -B checks/check_routes.py
python -B -m unittest discover -s checks -p test_review.py
python -B checks/package_release.py --output /tmp/striker-assets
python checks/install/native_smoke.py /tmp/striker-assets/striker-installer.zip \
  --opencode /path/to/opencode --codex /path/to/codex --result native-result.json
```

The last smoke runs on Linux in a fresh writable temporary home and Git project. It uses the actual ZIP wrapper, checks all bundled skill bytes, invokes Codex's app-server skill discovery and starts a loopback-only OpenCode service. A deterministic local mock requests the host's real skill tool and observes delivery of the skill text in the next provider request. No real model credentials, inference cost or user configuration is required. The smoke checks registration and invocation mechanics, not the quality of a live model's plan.

## Verified results

- Installer integration tests: **18/18** on Node 24.24.0, including idempotence, exact inventory, missing/corrupt/extra payload, linked payload and destination refusal, same-name conflicts, stale ownership receipt, safe adoption/verified backup, failure cleanup, cross-filesystem update (`/tmp` vs `/dev/shm`), rollback after second-target activation and duplicate diagnostics.
- Portable package: 41 skill files, deterministic archive, manifest validated. Offline npm tarball execution reached the installer and produced exact copies in an isolated home. The canonical `skills` CLI 1.12.2 installed the v0.1.0 portable skill for both Codex and OpenCode with 41/41 exact files (the external audit assessment was unavailable during that run).
- Native result: [native-smoke-result.json](native-smoke-result.json). Actual installed Codex CLI 0.172.0-alpha.2 registered one enabled `striker` from the correct user skill path. Actual OpenCode 2.6.7 registered exactly one skill and one `/striker` command; the returned skill body matched the installed source; executing the command returned HTTP 204 and expanded the user's argument. The mock provider requested the actual `skill` tool and its subsequent request contained the Striker instructions. Zero real model calls.
- The Windows `INSTALL.cmd` wrapper follows the same Node installer, but Windows OS execution was not performed. Arbitrary host-specific overrides, unsupported custom harnesses, provider authentication/inference, and destructive hardware/filesystem interruptions are not covered by this smoke. The installer does not claim to control those.

The result does not select or enable an experimental planning variant. A conflicting user skill or command is not silently removed; an explicit adoption preserves previous data. Do not mix multiple separate installations of the same skill.
