"""Audit one private OpenCode 1.19.6 JSONL plan without printing the plan or tools' contents."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

SKILL = Path(__file__).resolve().parents[2] / "striker"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(catalog, events, mode, skill=SKILL, require_project_turns=False):
    require(mode in {"baseline", "repository"}, "Unexpected mode")
    require(not require_project_turns or mode == "repository", "Project-turn check requires repository mode")
    baseline = mode == "baseline"
    names = [e if isinstance(e, str) else e["name"] for e in catalog]
    expected = ["customize-opencode"] + ([] if baseline else ["striker"])
    require(sorted(names) == expected, "Unexpected skill catalog. Check HOME, XDG and parent directories.")
    routes = runpy.run_path(str(skill / "scripts/review.py"))["routes"](skill)
    chain = routes["repository"] + routes["final"]
    cards = {
        file: "<content>\n" + "\n".join(
            f"{i}: {s}" for i, s in enumerate(
                (skill / "references" / file).read_text(encoding="utf-8").splitlines(), 1
            )
        ) + "\n" for file in chain
    }
    body = (skill / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
    sessions, names_used, opened, sources = set(), [], [], []
    step, stopped, texts = 1, False, []
    tool_steps, activations = [], []
    for line in events:
        if not line.strip():
            continue
        event = json.loads(line)
        require(event["type"] != "error", "OpenCode reported an error")
        require(not stopped, "Extra event after completion")
        require(event["sessionID"], "Missing session ID")
        sessions.add(event["sessionID"])
        part = event["part"]
        if event["type"] == "text":
            texts.append(part["text"])
        elif event["type"] == "tool_use":
            name, state = part["tool"], part["state"]
            require(name in {"grep", "glob", "read", "list", "skill"}, "Unexpected tool")
            tool_steps.append(step)
            args = state["input"]
            path = (args.get("filePath") or args.get("path") or args.get("pattern") or "").replace("\\", "/")
            skill_path = "/striker/" in path or path.endswith("/striker")
            if baseline:
                require(name != "skill" and not skill_path, "Skill access in the baseline")
            if state["status"] != "completed":
                continue
            if name == "skill":
                names_used.append(state["input"]["name"])
                require(body in state["output"].replace("\r\n", "\n"), "Different or incomplete SKILL.md")
                activations.append(step)
            elif name == "read" and "/striker/references/" in path:
                key = path.split("/striker/references/", 1)[1]
                require(key in cards and cards[key] in state["output"].replace("\r\n", "\n"),
                        f"Unexpected, changed or partial card on step {step}")
                opened.append((step, key))
            elif not skill_path:
                sources.append(step)
            else:
                raise ValueError(f"Unexpected access to the skill directory on step {step}")
        elif event["type"] == "step_finish":
            require(part["reason"] in {"tool-calls", "stop"}, "Incomplete step")
            require(part["reason"] != "stop" or step not in tool_steps, "Tool in final response")
            stopped = part["reason"] == "stop"
            if not stopped:
                step += 1
                texts = []
    require(len(sessions) == 1 and stopped and len(texts) == 1 and texts[0].strip(),
            "Expected one session and one final answer")
    if not baseline:
        require(names_used == ["striker"], "Expected one successful Striker activation")
        require([key for _, key in opened] == chain, "Missing, repeated or out-of-order cards")
        require(activations[0] < opened[0][0], "Card opened before activation finished")
        require(len(set(n for n, _ in opened)) == len(chain), "Cards batched in a single model turn")
        require(all(tool_steps.count(n) == 1 for n, _ in opened), "Card read mixed with another tool")
    gaps = sum(any(a < i < b for i in sources) for (a, _), (b, _) in zip(opened, opened[1:]))
    if require_project_turns:
        require(gaps == len(chain) - 1, f"Separate project checks in only {gaps}/{len(chain) - 1} intervals")
    return dict(mode=mode, steps=step, cards=len(opened), project_tools=len(sources),
                intervals_with_project_tools=gaps, answer_sha256=sha256(texts[0].encode()).hexdigest())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("baseline", "repository"))
    parser.add_argument("catalog", type=Path, help="opencode debug skill > catalog.json")
    parser.add_argument("events", type=Path, help="opencode run --format json ... > run.jsonl")
    parser.add_argument("--require-project-turns", action="store_true",
                        help="Also require a successful separate project tool turn between every two cards")
    args = parser.parse_args()
    try:
        with args.events.open(encoding="utf-8-sig") as file:
            catalog = json.loads(args.catalog.read_text(encoding="utf-8-sig"))
            print(json.dumps(audit(catalog, file, args.mode, require_project_turns=args.require_project_turns)))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Session audit failed: {exc}", file=sys.stderr)
        raise SystemExit(2)
