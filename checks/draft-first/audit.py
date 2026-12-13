#!/usr/bin/env python3
"""Check an actual OpenCode draft and edit trace locally. Never print the plan."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import re
import runpy
import sys

import capture


SKILL = Path(__file__).resolve().parents[2] / "striker"
READ = {"read", "glob", "list", "grep", "skill"}
WRITE = {"write", "edit"}


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(data):
    return sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def catalog(entries, installed):
    names = [e if isinstance(e, str) else e["name"] for e in entries]
    expected = ["customize-opencode"] + (["striker"] if installed else [])
    require(sorted(names) == expected, "Unexpected skill inventory; check HOME, XDG and ancestors")


def steps(events):
    n = 0
    for event in events:
        if event["type"] == "step_start":
            n += 1
        if event["type"] == "tool_use":
            p = event["part"]
            yield n, p["tool"], p["state"]


def card_routes(skill):
    table = runpy.run_path(str(skill / "scripts/review.py"))["routes"](skill)
    return table["repository"] + table["final"]


def trace_metrics(calls, chain):
    """Treat order, batching and actual changes as separate observations."""
    cards = [(i, f) for i, t, f, ok in calls if t == "card" and ok]
    steps = [i for i, _ in cards]
    edits = [i for i, t, _, ok in calls if ok and t in WRITE]
    working_reads = [i for i, t, _, ok in calls if t == "draft" and ok]
    source_steps = {i for i, t, _, ok in calls if t == "source" and ok}

    def intervals(ids):
        return sum(any(a < i < b for i in ids) for a, b in zip(steps, steps[1:]))

    return {
        "cards": len(cards), "card_turns": len(set(steps)),
        "ordered": [f for _, f in cards] == chain,
        "isolated": bool(cards) and all(sum(k == i for k, *_ in calls) == 1 for i in steps),
        "read_before_cards": bool(working_reads and cards and min(working_reads) < steps[0]),
        "source_intervals": intervals(source_steps),
        "edit_intervals": intervals(edits),
        "writes": len(edits),
        "write_errors": sum(t in WRITE and not ok for _, t, _, ok in calls),
        "read_after_edits": bool(working_reads and cards and max(working_reads) > max(steps + edits)),
    }


def lines(text):
    return text.replace("\r\n", "\n").removesuffix("\n").split("\n")


def matching_range(output, text):
    """Match OpenCode's numbered read lines to the exact expected document."""
    wanted = lines(text)
    rendered = output.replace("\r\n", "\n").partition("<content>\n")[2]
    first = last = None
    for row in rendered.split("\n"):
        m = re.fullmatch(r"([1-9][0-9]*): (.*)", row)
        if not m:
            break
        n = int(m[1])
        if n > len(wanted) or wanted[n - 1] != m[2] or (last is not None and n != last + 1):
            return None
        first = first or n
        last = n
    if first is None:
        return None
    footer = re.search(r"\n\((?:End of file - total |Showing lines \d+-\d+ of )(\d+)\b", rendered)
    if footer and int(footer[1]) != len(wanted):
        return None
    return first, last, len(wanted)


def complete(ranges):
    """Accept several read calls only when their union covers exactly one version."""
    end = total = 0
    for first, last, length in sorted(ranges):
        if not (1 <= first <= last <= length and first <= end + 1) or total not in (0, length):
            return False
        end, total = max(end, last), length
    return end == total > 0


def shows_text(output, text):
    covered = matching_range(output, text)
    return bool(covered and complete([covered]))


def visible_root(review, skill):
    """Use the mount reported by OpenCode. A repo may legitimately be named striker."""
    roots = set()
    for _, name, state in steps(map(json.loads, review)):
        if name == "skill" and state["status"] == "completed" and state["input"]["name"] == "striker":
            match = re.search(r"^Base directory for this skill: (.+)$", state["output"], re.MULTILINE)
            if match:
                roots.add(posixpath.normpath(match.group(1).rstrip("\r").replace("\\", "/")))
    require(len(roots) <= 1, "Multiple skill roots in this session")
    return next(iter(roots), skill.resolve().as_posix())


def checkpoints(calls, chain, skill):
    """Count tool evidence, not the relevance or correctness of the lookup."""
    marks = [step for step, tool, _, ok in calls if tool == "card" and ok]
    slots = [j for j, key in enumerate(chain, 1)
             if "**Source checkpoint." in (skill / "references" / key).read_text(encoding="utf-8")]
    first, any_source = [], []
    for j in slots:
        lower = marks[j - 1]
        upper = marks[j] if j < len(marks) else float("inf")
        gap = [(i, tool, ok) for i, tool, _, ok in calls if lower < i < upper]
        if any(tool == "source" and ok for _, tool, ok in gap):
            any_source.append(j)
            if gap[0][1] == "source" and gap[0][2]:
                first.append(j)
    return {"checkpoints": slots, "source_first": first, "source_in_interval": any_source}


def audit(plan, review, saved, location, skill=SKILL, snapshot=None):
    """plan=None checks a single direct invocation; otherwise a same-chat continuation."""
    review_session, chat_text = capture.capture(review)
    root = visible_root(review, skill)

    def skill_path(path):
        return path == root or path.startswith(root + "/")
    before = None
    if plan is not None:
        session, before = capture.capture(plan)
        require(session == review_session, "Not a continuation of the draft session")
        for _, name, state in steps(map(json.loads, plan)):
            require(name in READ - {"skill"}, "Draft used a skill or a non-read tool")
            args = state["input"]
            path = str(args.get("filePath", args.get("path", ""))).replace("\\", "/")
            require(not skill_path(posixpath.normpath(path)), "Skill path during the draft")
    chain = card_routes(skill)
    body = (skill / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
    calls, card_steps, activations = [], [], []
    first_save = 0
    before_reads, after_reads = [], []
    for i, name, state in steps(map(json.loads, review)):
        require(name in READ | WRITE, f"Unexpected tool at step {i}")
        ok = state["status"] == "completed"
        args = state["input"]
        path = str(args.get("filePath", args.get("path", ""))).replace("\\", "/")
        path = posixpath.normpath(path)
        if name in WRITE:
            if ok:
                require(path == location, f"Write outside authorized file at step {i}")
                if before is None:
                    require(name == "write" and args["content"].strip(), "No initial full write")
                    before, first_save = args["content"], i
            calls.append((i, name, path, ok))
        elif name == "skill":
            if ok:
                require(args["name"] == "striker" and body in state["output"].replace("\r\n", "\n"),
                        "Unexpected skill or package")
                activations.append(i)
            calls.append((i, name, path, ok))
        elif path == location and name == "read":
            if ok:
                if before and (part := matching_range(state["output"], before)):
                    before_reads.append((i, part))
                if part := matching_range(state["output"], saved.decode("utf-8")):
                    after_reads.append((i, part))
            calls.append((i, "draft", path, ok))
        elif path.startswith(root + "/references/"):
            key = path.removeprefix(root + "/references/")
            require(name == "read" and before and first_save < i, "Reference access before initial draft")
            require(key in chain, f"Expected the repository route; unexpected reference at step {i}")
            if ok:
                card = (skill / "references" / key).read_text(encoding="utf-8")
                numbered = "\n".join(f"{n}: {line}" for n, line in enumerate(card.splitlines(), 1))
                require("<content>\n" + numbered + "\n" in state["output"].replace("\r\n", "\n"),
                        f"Partial or different card at step {i}")
                card_steps.append(i)
            calls.append((i, "card", key, ok))
        else:
            require(not skill_path(path), f"Unexpected skill directory access at step {i}")
            calls.append((i, "source", path, ok))
    require(before and saved and saved.strip(), "Missing or empty working file")
    require(len(activations) == 1 and card_steps and activations[0] < card_steps[0], "Activation order")
    metrics = trace_metrics(calls, chain)
    require(metrics["ordered"] and metrics["isolated"] and metrics["read_before_cards"],
            "Expected a draft read followed by the fixed chain, one card alone per turn")
    metrics.update(checkpoints(calls, chain, skill))
    writes = [i for i, t, _, ok in calls if t in WRITE and ok]
    require([i for i in writes if i <= card_steps[0]] == ([] if plan is not None else [first_save]),
            "Draft was changed before the first review question")
    require(complete(part for i, part in before_reads if first_save < i < card_steps[0]),
            "Missing full read of the original draft")
    require(complete(part for i, part in after_reads if i > max(card_steps + writes)),
            "Missing full read after final card and last edit")
    if snapshot is not None:
        require(snapshot == before.encode("utf-8"), "Initial file snapshot not identical to the draft")
    return {
        "draft_sha256": digest(before), "saved_sha256": digest(saved),
        "chat_sha256": digest(chat_text), "chat_matches": chat_text.encode() == saved,
        "changed": before.encode() != saved, "snapshot_verified": snapshot is not None, **metrics,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--draft", type=Path, help="Omit only for direct one-request review")
    parser.add_argument("--catalog-before", type=Path)
    parser.add_argument("--catalog-after", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--saved", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path, help="Trusted byte copy saved before the first card")
    parser.add_argument("--path", default="/review/answer.md", help="Path as observed by OpenCode")
    parser.add_argument("--skill", type=Path, default=SKILL, help="Exact version installed for the run")
    args = parser.parse_args()
    require(bool(args.draft) == bool(args.catalog_before), "Pass the draft and first catalog together")
    if args.catalog_before:
        catalog(json.loads(args.catalog_before.read_bytes()), False)
    catalog(json.loads(args.catalog_after.read_bytes()), True)
    plan = args.draft.read_bytes().splitlines() if args.draft else None
    review = args.review.read_bytes().splitlines()
    result = audit(plan, review, args.saved.read_bytes(), args.path.replace("\\", "/"), args.skill,
                   args.snapshot.read_bytes() if args.snapshot else None)
    print(json.dumps(result))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"Review trace check failed: {exc}")
