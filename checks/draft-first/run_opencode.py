#!/usr/bin/env python3
"""Run OpenCode Plan, then review a major repository change via the fixed repository route."""

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import audit
import capture


def check_path(path):
    if any(c in str(path) for c in "*?[]{}!\\\r\n"):
        raise ValueError("Use simple absolute POSIX paths without wildcard characters or line breaks")
    return path.as_posix()


def config(base, project, skill=None, target=None):
    """Process-local overrides. No edits to user or project settings."""
    cfg = dict(base)
    permission = {
        "*": "deny", "read": "allow", "glob": "allow", "grep": "allow", "list": "allow",
        "skill": "allow", "external_directory": {"*": "deny"},
    }
    agents = {"plan": {"temperature": 0}}
    if target is not None:
        if target.is_relative_to(project) or target.name != "answer.md":
            raise ValueError("The scratch file must be outside the project")
        relative = check_path(Path(os.path.relpath(target, project)))
        permission["external_directory"].update({
            check_path(skill) + "/*": "allow", check_path(target.parent) + "/*": "allow",
        })
        permission["edit"] = {"*": "deny", relative: "allow"}
        cfg["skills"] = {"paths": [check_path(skill)]}
        agents["review"] = {"mode": "primary", "temperature": 0}
    cfg.update(permission=permission, agent=agents, share="disabled", autoupdate=False)
    return cfg


def environment(config):
    updates = {"OPENCODE_CONFIG_CONTENT": json.dumps(config, ensure_ascii=False)}
    for flag in ("AUTOUPDATE", "AUTO_SHARE", "TERMINAL_TITLE", "PROJECT_CONFIG", "DEFAULT_PLUGINS",
                 "LSP_DOWNLOAD"):
        updates["OPENCODE_DISABLE_" + flag] = "1"
    return {**os.environ, **updates}


def inventory(exe, env):
    result = subprocess.run([exe, "debug", "skill"], env=env, stdout=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, check=True)
    return json.loads(result.stdout)


def invoke(exe, model, prompt, env, agent, session=None, observe=None, record=None):
    command = [exe, "run", "--pure"]
    if session:
        command += ["--session", session]
    command += ["--agent", agent, "-m", model, "--title", "Architecture plan", "--format", "json", prompt]
    # No shell. Tool outputs may contain source; keep events in memory by default.
    events = []
    stream = record.open("xb") if record else nullcontext()
    with stream as log, subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stdin=subprocess.DEVNULL) as child:
        try:
            for line in child.stdout:
                if line.strip():
                    events.append(line)
                    if log:
                        log.write(line)
                        log.flush()
                    if observe:
                        observe(json.loads(line))
            if child.wait():
                raise subprocess.CalledProcessError(child.returncode, command)
        except BaseException:
            if child.poll() is None:
                child.terminate()
            raise
    return events


def warn_about_progress(events, filename="before.md"):
    # capture() has already required exactly one public text in the final stop step.
    earlier = sum(json.loads(line)["type"] == "text" for line in events if line.strip()) - 1
    if earlier:
        print(f"Plan emitted {earlier} earlier text block(s). Only the final answer was saved; "
              f"check {filename} against the original chat for omitted material.", file=sys.stderr)


def warn_about_review(result):
    if result["source_first"] != result["checkpoints"]:
        print("Not every source checkpoint was observed. Review assumptions in the saved plan.",
              file=sys.stderr)
    if result["changed"] and not result["edit_intervals"]:
        print("No successful edit between card reads. The file changed only after the last card.",
              file=sys.stderr)


def clean_revision(project, expected=None):
    """Check a trusted Git checkout at stage boundaries. Do not write the index."""
    def git(*args):
        try:
            return subprocess.check_output(
                ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                cwd=project, stdin=subprocess.DEVNULL,
            ).strip()
        except (OSError, subprocess.CalledProcessError) as exc:
            raise ValueError("--compare needs Git and a trusted checkout with a commit") from exc

    if git("rev-parse", "--show-prefix"):
        raise ValueError("Use --compare at the repository root")
    revision = git("rev-parse", "--verify", "HEAD").decode("ascii")
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("--compare requires a clean checkout before and after each stage")
    if expected is not None and revision != expected:
        raise ValueError("HEAD changed while comparing plans")
    return revision


def control(exe, args, plain, originals):
    print("Extra control: plain OpenCode Plan in a separate chat", file=sys.stderr, flush=True)
    events = invoke(exe, args.model, args.question, plain, "plan",
                    record=originals / "control.jsonl" if args.keep_events else None)
    sid, text = capture.capture(events)
    if any(tool not in audit.READ - {"skill"} for _, tool, _ in audit.steps(map(json.loads, events))):
        raise ValueError("Unexpected tool in the control")
    path = originals / "control.md"
    with path.open("xb") as file:
        file.write(text.encode("utf-8"))
    print(f"Control: {path}", file=sys.stderr, flush=True)
    warn_about_progress(events, path.name)
    return sid


def run(args):
    if os.name != "posix":
        raise ValueError("Use this launcher on Linux or in WSL; other path conventions are not verified")
    exe = shutil.which("opencode")
    if not exe:
        raise ValueError("Install and configure OpenCode first")
    project = Path.cwd().resolve()
    skill = audit.SKILL.resolve()
    if project.is_relative_to(skill.parent) or skill.parent.is_relative_to(project):
        raise ValueError("Run from the target project's root, outside the Striker checkout")
    check_path(project)
    check_path(skill)
    compare = getattr(args, "compare", False)
    if compare and args.direct:
        raise ValueError("--compare requires the two-stage workflow, not --direct")
    commit = clean_revision(project) if compare else None
    base = json.loads(os.environ.get("OPENCODE_CONFIG_CONTENT") or "{}")
    if not isinstance(base, dict) or set(base) & {"permission", "agent", "skills", "tools"}:
        raise ValueError("Use a clean CLI profile without conflicting inline permissions or agents")
    if not args.question.strip() or args.question.startswith("-"):
        raise ValueError("A nonempty project question is required")
    root = Path(tempfile.gettempdir()).resolve()
    if root.is_relative_to(project):
        raise ValueError("Set TMPDIR to a private writable location outside the project")
    check_path(root)
    plain = environment(config(base, project))
    if not args.direct:
        try:
            first_inventory = inventory(exe, plain)
            audit.catalog(first_inventory, False)
        except ValueError:
            raise ValueError("Plan sees installed skills. Use a clean profile or --direct.") from None
    folder = Path(tempfile.mkdtemp(prefix="striker-", dir=root))
    target = folder / "answer.md"
    review = environment(config(base, project, skill, target))

    def check_installation():
        catalog = inventory(exe, review)
        entries = [e for e in catalog if e["name"] == "striker"]
        if len(entries) != 1 or Path(entries[0]["location"]).resolve() != skill / "SKILL.md":
            raise ValueError("OpenCode did not select this checkout's Striker. Check duplicate installations.")
        audit.catalog(catalog, True)
        return [s["name"] for s in catalog]

    if args.check_only:
        try:
            check_installation()
        finally:
            folder.rmdir()
        print("Skill discovery OK. This does not test write permissions or call the planner.", file=sys.stderr)
        return
    print(f"Private scratch: {target}", file=sys.stderr, flush=True)
    draft = session = initial = None
    originals = Path(tempfile.mkdtemp(prefix="striker-before-", dir=root))
    baseline = originals / "before.md"

    def snapshot(data):
        with baseline.open("xb") as file:
            file.write(data)
        print(f"Original: {baseline}", file=sys.stderr, flush=True)

    def first_write(event):
        nonlocal initial
        if initial is not None or event["type"] != "tool_use":
            return
        tool = event["part"]
        if (tool["tool"] == "write" and tool["state"]["status"] == "completed"
                and tool["state"]["input"].get("filePath") == str(target)):
            if target.is_symlink() or not target.is_file():
                raise ValueError("Not a regular scratch file")
            initial = target.read_bytes()
            snapshot(initial)

    if args.direct:
        prompt = f"Вызови навык striker. Временный файл плана: {target}. {args.question}"
    else:
        if compare:
            with (originals / "commit.txt").open("x", encoding="ascii") as file:
                file.write(commit + "\n")
            first = control(exe, args, plain, originals)
            clean_revision(project, commit)
            audit.catalog(inventory(exe, plain), False)
        print("1/2 OpenCode Plan", file=sys.stderr, flush=True)
        draft = invoke(exe, args.model, args.question, plain, "plan",
                       record=originals / "plan.jsonl" if args.keep_events else None)
        session, text = capture.capture(draft)
        if compare:
            if session == first:
                raise ValueError("Control and draft must use separate chats")
            clean_revision(project, commit)
        initial = text.encode("utf-8")
        with target.open("xb") as file:
            file.write(initial)
        snapshot(initial)
        warn_about_progress(draft)
        prompt = ("Вызови навык striker. Готовый план из предыдущего ответа сохранён в "
                  f"{target}. Проверь его карточками и внеси правки только в этот файл. "
                  "Код проекта не меняй. Покажи итоговый план.")
    skills = check_installation()
    print("Reviewing saved plan" if draft else "Drafting and reviewing", file=sys.stderr, flush=True)
    if args.keep_events:
        # Never save the process environment or provider configuration.
        (originals / "catalog.json").write_text(json.dumps(skills), encoding="utf-8")
        if draft:
            (originals / "initial.json").write_text(json.dumps([s["name"] for s in first_inventory]),
                                                    encoding="utf-8")
    events = invoke(exe, args.model, prompt, review, "review", session, first_write if args.direct else None,
                    record=originals / "review.jsonl" if args.keep_events else None)
    if target.is_symlink() or not target.is_file():
        raise ValueError("Expected a regular saved answer file")
    saved = target.read_bytes()
    if initial is None:
        raise ValueError("Missing complete draft before review")
    result = audit.audit(draft, events, saved, str(target), snapshot=initial)
    if compare:
        clean_revision(project, commit)
        if (originals / "control.md").read_bytes() == initial:
            print("Control and draft were identical in two separate chats.", file=sys.stderr)
    print(f"Checked {result['cards']} card turns; changed={result['changed']}; "
          f"chat equals file={result['chat_matches']}", file=sys.stderr)
    print(f"Source lookup first after cards {result['source_first']} of {result['checkpoints']}; "
          f"intervals with edits={result['edit_intervals']}", file=sys.stderr)
    warn_about_review(result)
    sys.stdout.buffer.write(saved)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Your configured OpenCode provider/model")
    parser.add_argument("--compare", action="store_true",
                        help="Also generate a plain control in a separate chat (extra usage; clean Git root)")
    parser.add_argument("--direct", action="store_true", help="Single request with the skill visible up front")
    parser.add_argument("--keep-events", action="store_true",
                        help="Save private raw tool events next to before.md; these may include source code")
    parser.add_argument("--check-only", action="store_true", help="Check discovery without requesting a plan")
    parser.add_argument("question", help="Architecture plan for the current repository, not a short decision or credentials")
    try:
        run(parser.parse_args())
    except subprocess.CalledProcessError as exc:
        sys.exit(f"OpenCode exited with status {exc.returncode}; no completed review claimed")
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"Could not verify a complete review: {exc}")
