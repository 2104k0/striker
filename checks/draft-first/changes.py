#!/usr/bin/env python3
"""Replay observed public answer.md versions, optionally diff an interval between card reads."""

import argparse
from difflib import unified_diff
import json
from pathlib import Path
import re
import sys

from audit import digest, require


ROOT = Path(__file__).resolve().parent


def replay(initial, edits, snapshots):
    """Each edit replaces a slice of the preceding Unicode text, not of its UTF-8 bytes."""
    require(isinstance(edits, list) and len(edits) + 1 == len(snapshots), "Missing or extra edits")
    versions = [initial]
    for i, record in enumerate(snapshots):
        if i:
            row = edits[i - 1]
            require(isinstance(row, list) and len(row) == 3, "Expected offset, count, text")
            offset, count, replacement = row
            previous = versions[-1]
            require(type(offset) is int and type(count) is int and isinstance(replacement, str)
                    and 0 <= offset <= offset + count <= len(previous), "Invalid edit range")
            versions.append(previous[:offset] + replacement + previous[offset + count:])
        data = versions[-1].encode("utf-8")
        require(len(data) == record["bytes"] and digest(data) == record["sha256"],
                f"Snapshot {i} does not match the trace")
    return versions


def checked_versions(trace_path, trace):
    stem = trace_path.stem
    suffix = "-before.md" if trace["phase"] == "direct" else "-draft.md"
    first = trace_path.with_name(stem + suffix).read_bytes().decode("utf-8")
    edits = json.loads((ROOT / "changes" / (trace["run"] + ".json")).read_bytes())
    versions = replay(first, edits, trace["snapshots"])
    require(versions[-1].encode("utf-8") == trace_path.with_suffix(".md").read_bytes(),
            "Last snapshot differs from the published result")
    return versions


def intervals(trace):
    """Only snapshots strictly between successive reads. Never assign simultaneous edits."""
    marks = [(s["n"], t["path"].split("/")[-1]) for s in trace["steps"] for t in s["tools"]
             if t["tool"] == "read" and t["ok"] and t.get("sha256")]
    points = [s["n"] for s in trace["snapshots"]]
    require(marks and points[0] < marks[0][0], "No draft before review")
    for j, (step, name) in enumerate(marks):
        stop = marks[j + 1][0] if j + 1 < len(marks) else len(trace["steps"]) + 1
        require(step < stop and step not in points, "Simultaneous card or edit; use --snapshot")
        first = sum(n < step for n in points) - 1
        last = sum(n < stop for n in points) - 1
        yield j + 1, step, name, first, last


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", help="e.g. jsb-v10")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--card", type=int, help="Diff after the Nth card and before the next, starting at 1")
    group.add_argument("--snapshot", type=int, help="Emit the complete observed version N; 0 = original")
    args = parser.parse_args()
    require(re.fullmatch(r"[a-z]+-[svfx][0-9]+", args.run), "Expected a review ID")
    project, tag = args.run.split("-")
    path = ROOT / project / (tag + ".json")
    trace = json.loads(path.read_bytes())
    require(trace["run"] == args.run, "Wrong trace")
    versions = checked_versions(path, trace)
    if args.snapshot is not None:
        require(0 <= args.snapshot < len(versions), "No such snapshot")
        sys.stdout.buffer.write(versions[args.snapshot].encode("utf-8"))
        return
    windows = list(intervals(trace))
    if args.card is not None:
        require(1 <= args.card <= len(windows), "No such card")
        _, _, name, a, b = windows[args.card - 1]
        # Render only; --snapshot preserves exact bytes including the last newline.
        lines = unified_diff(versions[a].splitlines(), versions[b].splitlines(),
                             f"before {name} #{a}", f"after {name} #{b}", lineterm="")
        for line in lines:
            print(line)
        return
    for i, step, name, a, b in windows:
        print(f"{i:2}  step {step:3}  {name:23} snapshots {a} -> {b}")


if __name__ == "__main__":
    main()
