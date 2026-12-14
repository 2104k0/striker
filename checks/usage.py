#!/usr/bin/env python3
"""Account for requests once, including all pilots, controls and incomplete runs.

Only use the published receipts. Never sum aggregate tables, ratings, local
tests, clones of the same session or the API's separate total_tokens field.
Run with Python 3.10+ from any directory.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODEL = "deepseek/deepseek-v4.1-flash-1017"
COUNTERS = ("input", "cached", "output")


def require(test, name):
    if not test:
        raise ValueError(name)


def group(shelf, tag):
    project, arm = tag.split("-", 1)
    if shelf == "architecture":
        return "01 initial, not draft-first"
    if shelf == "focus":
        return "07 candidate v" + arm[1:3]
    if shelf == "transfer":
        return "08 independent transfer"
    require(shelf == "draft-first", shelf)
    if arm.startswith(("v", "s", "x", "d")):
        return "02 development / CLI"
    if arm.startswith("n"):
        return "04 ordinary re-review" if arm[2] in "12" else "06 extension re-review"
    if project in {"httpx", "rg"} and arm[2] in "34":
        return "05 extension 1200 s"
    return "03 original comparison"


def count(item, name):
    requests = item["requests"]
    steps = item.get("steps")
    if steps:
        used = {k: sum(s[k] for s in steps) for k in COUNTERS}
        completed = len(steps)
        if "input" in item:
            require(all(item[k] == used[k] for k in COUNTERS), name)
        if "http_errors" in item:
            require(requests == completed + len(item["http_errors"]), name)
    else:
        used = {k: item[k] for k in COUNTERS}
        completed = item["completed_calls"]
    unknown = requests - completed
    require(0 <= completed <= requests and all(type(x) is int and x >= 0 for x in used.values()), name)
    require(used["cached"] <= used["input"], name)
    for field in ("unknown_usage", "calls_with_unknown_usage"):
        if field in item:
            require(unknown == item[field], name)
    if "completed_calls" in item:
        require(item["completed_calls"] == completed, name)
    return Counter(rows=1, requests=requests, known=completed, unknown=unknown,
                   total=used["input"] + used["output"], **used)


def receipts():
    seen = set()
    for shelf in ("architecture", "draft-first", "focus", "transfer"):
        for path in sorted((ROOT / shelf).rglob("*.json")):
            item = json.loads(path.read_bytes())
            if not isinstance(item, dict) or "requests" not in item:
                continue
            name = item.get("run", item.get("trial"))
            require(name and re.fullmatch(r"[a-z]+-[a-z][0-9]+(?:-draft)?", name), path)
            require(name not in seen and item["model"] == MODEL, name)
            seen.add(name)
            yield shelf, name, count(item, name), item


def main():
    blocks, projects, total = defaultdict(Counter), defaultdict(Counter), Counter()
    for shelf, name, values, _ in receipts():
        blocks[group(shelf, name)].update(values)
        projects[name.split("-", 1)[0]].update(values)
        total.update(values)
    require(sum(blocks.values(), Counter()) == sum(projects.values(), Counter()) == total, "Mismatch")
    fields = ("rows", "requests", "known", "unknown", *COUNTERS, "total")
    print("scope".ljust(30), *(key.rjust(11) for key in fields))
    for k, data in [*sorted(blocks.items()), *sorted(projects.items()), ("total", total)]:
        print(k.ljust(30), *(str(data[key]).rjust(11) for key in fields))


if __name__ == "__main__":
    main()
