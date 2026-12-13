#!/usr/bin/env python3
"""Save one completed OpenCode CLI plan to a new scratch file, never to the project."""

import argparse
import json
import os
import re
from pathlib import Path
import sys
import tempfile


def capture(lines):
    """Return the session ID and last complete answer. Do not copy tool outputs."""
    session = None
    finished = False
    active = False
    texts = []
    for line in lines:
        if not line.strip():
            continue
        event = json.loads(line)
        if finished or event["type"] == "error":
            raise ValueError("Unexpected event after stop or OpenCode failure")
        if not session:
            session = event["sessionID"]
        if not re.fullmatch(r"ses_[A-Za-z0-9_-]+", session or "") or event["sessionID"] != session:
            raise ValueError("Expected one OpenCode session")
        kind = event["type"]
        if kind == "step_start":
            if active:
                raise ValueError("Step boundary missing")
            active = True
            texts = []
        elif kind == "text":
            if not active:
                raise ValueError("Text outside a model step")
            texts.append(event["part"]["text"])
        elif kind == "step_finish":
            reason = event["part"]["reason"]
            if not active or reason not in ("stop", "tool-calls"):
                raise ValueError("Incomplete model response")
            active = False
            finished = reason == "stop"
    if not finished or len(texts) != 1 or not texts[0].strip():
        raise ValueError("No complete final text")
    return session, texts[0]


def save(text, parent=None, project=None):
    """Allocate private scratch. Never write into a specified, pre-existing answer."""
    project = (project or Path.cwd()).resolve()
    root = Path(parent or tempfile.gettempdir()).resolve(strict=True)
    if root.is_relative_to(project):
        raise ValueError("Use scratch outside the project")
    directory = Path(tempfile.mkdtemp(prefix="striker-", dir=root))
    target = directory / "answer.md"
    with target.open("xb") as file:
        file.write(text.encode("utf-8"))
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch-parent", type=Path, help="Existing private temporary parent")
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="Project root")
    args = parser.parse_args()
    session, text = capture(sys.stdin.buffer)
    path = save(text, args.scratch_parent, args.project)
    print(json.dumps({"session": session, "path": os.fspath(path)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"Could not capture plan: {exc}")
