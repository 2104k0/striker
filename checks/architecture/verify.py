"""Audit the published OpenCode traces, card order and blind panel arithmetic.

Reads only the local checkout. This verifies consistency, not authenticity or
the correctness of the engineering judgement. Python 3.10+; no dependencies.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from statistics import mean

ROOT = Path(__file__).resolve().parent
SKILL = ROOT.parents[1] / "striker"
PREFIX = "Вызови навык striker. "
NAME = "deepseek/deepseek-v4.1-flash-1017"
DEVELOPMENT = {
    "v0": "2b6767010298b6e4ae134b202709a2f8d5136b4addfceccfc1d915d575d5ddcf",
    "v1": "b1693d8ac937934cbb7bcca395e2c3c4fe45cef36a989093f151f92306c224ad",
    "v2": "716b0c50ab08038a41b332d1542789f242f4c766600002a629665abeee515180",
}
PILOTS = {
    "v3": "614fa5d78251557a6fa367b2221fab0a0c5c06332e1492dc67e55ec1ed002718",
    "v4": "db8b2e155f02c6cedfba7d1fb7e5a7e16d094d08fdf275d898bd1eff638f1001",
    "v5": "c2e9bdc6b8f5ad52a920c01e8bceef4dce8f9afbf94f462d56f7fd03eb49d2a0",
    "v6": "a03df89ed00d2a8c7939ef09231593fcdc810b15827db35c6f69b34972183b33",
    "v7": "cdbccfdd424ae3d78a396446a23c725441d42cfe51eac282ce0d9f095cd13263",
    "v8": "93f201e56c9f4d92966672d5536024305b3548dcf2d55bc37016f8674a802096",
    "v9": "a366e29db2f236e5a2e060a671fc7398b55330b8bb502c5bc11b05b539155f4d",
}
REVISIONS = {
    "jsb": "b67c47b0530c66e3a15d2c40d6c210f1272a911b",
    "owui": "f8e9e6cef585b4bb83029d717ac4bef47ddb2a28",
}
GROUP_RULE = "be2de8ba9056b1c53125a87fe2de117b3b84efca"
STOP_RULE = "153f0ad236c3d023c3b4d05e4a7149c5de9e3267"


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def package_hash(path):
    result = sha256()
    for file in sorted(path.rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts:
            result.update(file.relative_to(path).as_posix().encode())
            result.update(b"\0")
            result.update(bytes.fromhex(digest(file)))
    return result.hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inspect(path, latest, expected):
    info = load(path)
    name = info["run"]
    check(name == path.parent.name + "-" + path.stem, f"{name}: wrong path")
    check(info["model"] == NAME and info["opencode"] == "1.19.6", f"{name}: setup")
    check(info["temperature"] == 0 and info["agent"] == "plan", f"{name}: settings")
    check(info["project"] == path.parent.name, f"{name}: project name")
    check(info["revision"] == REVISIONS[info["project"]], f"{name}: revision")
    check(re.fullmatch(r"[a-f0-9]{64}", info["session_sha256"]), f"{name}: session")
    base = path.stem.startswith("b")
    package = None if base else DEVELOPMENT.get(path.stem, PILOTS.get(path.stem, latest))
    check(info["package_sha256"] == package, f"{name}: installed package")
    catalog = ["customize-opencode"] + ([] if base else ["striker"])
    check(sorted(info["catalog"]) == catalog, f"{name}: skill catalog")
    check(info["observed_striker"] is (not base), f"{name}: skill visibility")
    question = (path.parent / "question.md").read_text(encoding="utf-8").strip()
    check(info["prompt"] == ("" if base else PREFIX) + question, f"{name}: prompt drift")
    check(digest(path.with_suffix(".md")) == info["answer_sha256"], f"{name}: answer changed")
    steps = info["steps"]
    check(steps and steps[-1]["end"] == "stop" and not steps[-1]["tools"], f"{name}: no final answer")
    check(info["requests"] == len(steps) + len(info["http_errors"]), f"{name}: HTTP accounting")
    if "intermediate_text_steps" in info:
        text_steps = info["intermediate_text_steps"]
        check(len(text_steps) == info["prior_text_blocks"] and text_steps == sorted(text_steps)
              and all(1 <= i < len(steps) for i in text_steps), f"{name}: progress blocks")
    calls, opened, sources = [], [], []
    for n, step in enumerate(steps, 1):
        check(step["n"] == n, f"{name}: step order")
        check(all(type(step[key]) is int and step[key] >= 0 for key in ("input", "output", "cached"))
              and step["cached"] <= step["input"], f"{name}: usage")
        for tool in step["tools"]:
            check(tool["tool"] in {"read", "glob", "grep", "list", "skill"}, f"{name}: tool")
            if base:
                check(tool["tool"] != "skill" and not (tool.get("path") or tool.get("pattern", "")).startswith("@skill/"),
                      f"{name}: baseline attempted a skill call or read")
            if not tool["ok"]:
                continue
            if tool["tool"] == "skill":
                calls.append(tool["name"])
                continue
            target = tool.get("path") or tool.get("pattern", "")
            if tool.get("directory"):
                check(target == "@skill/references/repository" and tool["tool"] == "read"
                      and not tool.get("sha256"), f"{name}: skill directory receipt")
                print(f"  warning: {name} listed the repository card directory")
                continue
            if target.startswith("@skill/references/") and tool["tool"] == "read":
                rel = target.removeprefix("@skill/")
                check(".." not in Path(rel).parts and not Path(rel).is_absolute(), f"{name}: path")
                opened.append((n, rel.removeprefix("references/")))
                if info["package_sha256"] == latest:
                    check(tool.get("sha256") == digest(SKILL / rel), f"{name}: card changed: {rel}")
            elif not target.startswith("@skill/"):
                sources.append(n)
    check(calls == info["skill_calls"], f"{name}: activation")
    if base:
        check(not calls and not opened, f"{name}: contaminated baseline")
    elif "striker" not in calls:
        print(f"  warning: {name} has no successful skill call")
    if info["package_sha256"] == latest:
        if [p for _, p in opened] != expected:
            print(f"  warning: {name} diverged from the full repository route")
    ns = sorted(set(n for n, _ in opened))
    if len(ns) != len(opened):
        print(f"  warning: {name} batched card reads")
    if any(len(steps[n - 1]["tools"]) > 1 for n in ns):
        print(f"  warning: {name} mixed a card with other tools")
    evidence_gaps = sum(any(a < step < b for step in sources) for a, b in zip(ns, ns[1:]))

    def count(key):
        return sum(s[key] for s in steps)

    print(f"{name:16} {count('input'):>10} in {count('cached'):>10} cached "
          f"{count('output'):>7} out {len(steps):>3} steps {len(sources):>3} source tools "
          f"{len(opened):>2} cards / {len(ns):>2} steps / {evidence_gaps:>2} intervals with source tools")
    return info


def audit_transport(path, records):
    """Compare separately aggregated transport receipts with the step traces."""
    audit = load(path)
    check(audit["model"] == NAME and audit["temperature"] == 0 and audit["stream"] is True
          and audit["max_tokens"] == 32000 and audit["initial_messages"] == 2, "transport settings")
    check(audit["tools"] == ["glob", "grep", "read", "skill"], "effective tools")
    check(set(audit["runs"]) == set(records), "transport coverage")
    prompts, systems = defaultdict(set), defaultdict(set)
    for name, row in audit["runs"].items():
        info = records[name]
        check(row["requests"] == info["requests"] and row["completed"] == len(info["steps"]),
              f"{name}: transport counts")
        check([row["system"]] == info["system_sha256"], f"{name}: system prompt")
        check(all(re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("user", "system")), f"{name}: hashes")
        check(row["user_changes"] == row["system_changes"] == 0, f"{name}: message changes")
        installed = info["package_sha256"] is not None
        check(row["name_in_tools"] == 0, f"{name}: unexpected tool description")
        check(row["name_in_messages"] == (row["requests"] if installed else 0), f"{name}: visibility")
        check(0 <= row["after_activation"] <= row["requests"], f"{name}: activation count")
        check((row["after_activation"] > 0) == ("striker" in info["skill_calls"]), f"{name}: skill history")
        for key in ("input", "cached", "output"):
            check(row[key] == sum(step[key] for step in info["steps"]), f"{name}: {key} totals")
        prompts[info["prompt"]].add(row["user"])
        systems[info["package_sha256"]].add(row["system"])
    check(all(len(x) == 1 for x in prompts.values()), "different host messages for the same question")
    check(all(len(x) == 1 for x in systems.values()), "different system messages for the same package")


def audit_activations(path, records, stopped, latest):
    """The host can show a sample of file names without opening those cards."""
    rows = load(path)
    check(set(rows) == set(records) | stopped, "activation coverage")
    body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
    installed = sha256(body.encode()).hexdigest()
    bodies = defaultdict(set)
    for name, calls in rows.items():
        if name in stopped:
            package = (DEVELOPMENT | PILOTS)[name.split("-")[1]]
            check(len(calls) == 1, f"{name}: interrupted activation count")
        else:
            info = records[name]
            package = info["package_sha256"]
            steps = [s["n"] for s in info["steps"] for t in s["tools"]
                     if t["tool"] == "skill" and t["ok"] and t["name"] == "striker"]
            check([c["step"] for c in calls] == steps, f"{name}: activation steps")
        for call in calls:
            files = call["sample"]
            check(package is not None and re.fullmatch("[a-f0-9]{64}", call["body_sha256"]),
                  f"{name}: activation content")
            check(len(files) == len(set(files)) and all(
                re.fullmatch(r"[a-zA-Z0-9._/-]+", rel) and not rel.startswith("/") and ".." not in rel
                for rel in files), f"{name}: skill sample paths")
            if package == latest:
                check(call["body_sha256"] == installed, f"{name}: different SKILL.md")
                check(all((SKILL / rel).is_file() for rel in files), f"{name}: sample missing")
            bodies[package].add(call["body_sha256"])
    check(all(len(x) == 1 for x in bodies.values()), "different instructions for the same package")


def stopped_attempt(path, known_sessions, user_hash):
    """Check returned line ranges and counters, not the contents of private tool responses."""
    r = load(path)
    name = r["trial"]
    project, version = name.split("-")
    check(path.name == name + "-reads.json" and project == "owui" and version in {"v0", "v2", *PILOTS},
          f"{name}: unknown interrupted attempt")
    grouped = r["stop_reason"] == "repeated_groups"
    check(not r["completed_answer"] and r["stop_reason"] in {"repeated_reads", "repeated_groups"}
          and r["rule_commit"] == (GROUP_RULE if grouped else STOP_RULE), f"{name}: stop receipt")
    check(r["revision"] == REVISIONS[project] and r["package_sha256"] == (DEVELOPMENT | PILOTS)[version]
          and r["model"] == NAME, f"{name}: interrupted setup")
    check(r["catalog"] == ["customize-opencode", "striker"]
          and r["successful_skill_calls"] == ["striker"], f"{name}: interrupted skill")
    prompt = PREFIX + (ROOT / project / "question.md").read_text(encoding="utf-8").strip()
    check(r["prompt"] == prompt and r["user_message_sha256"] == user_hash, f"{name}: interrupted prompt")
    check(0 <= r["seconds_to_detection"] <= r["limit_seconds"] == 10800, f"{name}: duration")
    check(r["session_sha256"] not in known_sessions, f"{name}: session reused")
    for key in ("session_sha256", "rendered_tail_sha256", "system_message_sha256"):
        check(re.fullmatch(r"[a-f0-9]{64}", r[key]), f"{name}: invalid digest")
    check(r["requests"] == r["completed_calls"] + r["calls_with_unknown_usage"]
          and r["completed_calls"] > 0 and r["calls_with_unknown_usage"] >= 0
          and 0 <= r["cached"] <= r["input"] and r["output"] > 0, f"{name}: incomplete totals")
    ranges = r["ranges_first_last_new"]
    check(len(ranges) == r["reads"] <= r["tools"]["read"], f"{name}: read counts")
    seen, first_full, redundant = set(), None, 0
    for i, (start, end, new) in enumerate(ranges, 1):
        check(1 <= start <= end <= r["file_lines"], f"{name}: range outside file")
        current = set(range(start, end + 1))
        check(new == len(current - seen), f"{name}: wrong new-line count at read {i}")
        redundant += int(new == 0)
        seen.update(current)
        if first_full is None and len(seen) == r["file_lines"]:
            first_full = i
    check((len(seen), first_full, redundant) == (
          r["line_coverage"], r["first_full_coverage_at_read"], r["reads_with_no_new_lines"]),
          f"{name}: line coverage")
    same, repeat, end = r["identical_streak"], r["no_new_line_streak"], r["last_read_at_detection"]
    if grouped:
        count = r["group"]["length"]
        samples = r["group"]["signature"]
        check({row[0] for row in samples} == {"read", "grep"}
              and all(len(row) == 3 and all(re.fullmatch(r"[a-f0-9]{64}", part)
                                              for part in row[1:]) for row in samples),
              f"{name}: malformed group signature")
        check(150 <= count <= r["group"]["steps"] <= r["completed_calls"]
              and count <= min(end, r["tools"]["grep"])
              and len({tuple(pair[:2]) for pair in ranges[end-count:end]}) == 1
              and all(pair[2] == 0 for pair in ranges[end-count+1:end]),
              f"{name}: grouped read threshold")
    check((grouped or same >= 100 or repeat >= 200) and int(not grouped) <= same <= end <= len(ranges)
          and 0 <= repeat <= end, f"{name}: stop threshold")
    check(all(pair[:2] == ranges[end - 1][:2] for pair in ranges[end - same:end])
          and all(pair[2] == 0 for pair in ranges[end - repeat:end]), f"{name}: inconsistent streak")
    known_sessions.add(r["session_sha256"])
    if grouped:
        print(f"  {count} groups of repeated project reads and searches")
    print(f"{name:16} no answer; {r['input'] + r['output']} known tokens; "
          f"{same} identical, {repeat} reads with no new lines in reported streak")
    return name


def pilot_ratings(path, records, stopped):
    batches = load(path)
    expected = {
        "jsb-pilot": {"jsb-b01", "jsb-v0"},
        "jsb-dev": {"jsb-b01", "jsb-v0", "jsb-v1"},
        "owui-pilot": {"owui-b01", "owui-v1"},
        "jsb-prototype": {"jsb-b01", "jsb-v3"},
        "owui-prototype": {"owui-b01", "owui-v3"},
        "jsb-prototype4": {"jsb-b01", "jsb-v4"},
        "owui-prototype4": {"owui-b01", "owui-v4"},
        "jsb-prototype5": {"jsb-b01", "jsb-v5"},
        "owui-prototype5": {"owui-b01", "owui-v5"},
        "jsb-prototype6": {"jsb-b01", "jsb-v6"},
        "owui-prototype6": {"owui-b01", "owui-v6"},
        "jsb-prototype7": {"jsb-b01", "jsb-v7"},
        "owui-prototype7": {"owui-b01", "owui-v7"},
        "jsb-prototype8": {"jsb-b01", "jsb-v8"},
        "owui-prototype8": {"owui-b01", "owui-v8"},
        "jsb-prototype9": {"jsb-b01", "jsb-v9"},
        "owui-prototype9": {"owui-b01", "owui-v9"},
    }
    expected = {key: members for key, members in expected.items() if not members.intersection(stopped)}
    check(set(batches) == set(expected), "pilot coverage")
    for key, rows in batches.items():
        check(len(rows) == 2, f"{key}: pilot judge count")
        for entries in rows:
            names = [entry["run"] for entry in entries]
            check(set(names) == expected[key] and len(names) == len(set(names)), f"{key}: pilot members")
            for entry in entries:
                grades = entry["grades"]
                check(entry["run"] in records and len(grades) == 10
                      and all(type(x) is int and 0 <= x <= 2 for x in grades), f"{key}: pilot scores")
        check([r["run"] for r in rows[0]] == [r["run"] for r in reversed(rows[1])],
              f"{key}: pilot order")


def selection(records, diagnostics):
    """Apply the development rule recorded before the final two pilot runs."""
    differences = []
    for project in ("jsb", "owui"):
        treatment, baseline = project + "-v9", project + "-b01"
        if treatment not in records:
            return "v8"
        steps = [step["n"] for step in records[treatment]["steps"]
                 for tool in step["tools"] if tool.get("ok") and tool.get("sha256")]
        if len(steps) != 14 or len(set(steps)) != 14:
            return "v8"
        rows = diagnostics[project + "-prototype9"]
        values = {name: mean(sum(item["grades"]) for row in rows
                             for item in row if item["run"] == name)
                  for name in (treatment, baseline)}
        differences.append(values[treatment] - values[baseline])
    return "v9" if mean(differences) > 0 and min(differences) >= -2 else "v8"


def check_donor(records):
    version = selection(records, load(ROOT / "diagnostics.json"))
    check(version == "v8", "incorrect selection of the historical card set")
    print(f"Source for draft-first adaptation (not release scores): {version}")


def review_copies(path, records):
    for run, change in load(path).items():
        check(run in records, f"{run}: unknown masked run")
        answer = (ROOT / (run.replace("-", "/") + ".md")).read_bytes().decode("utf-8")
        i = change["start"]
        check(i >= 0 and answer.startswith(change["remove"], i), f"{run}: original masking text")
        text = answer[:i] + change["insert"] + answer[i + len(change["remove"]):]
        check(sha256(text.encode("utf-8")).hexdigest() == change["review_sha256"],
              f"{run}: reviewed text hash")


def scores(path, runs):
    panels = load(path)
    means = {}
    for run, rows in panels.items():
        check(run in runs and len(rows) == 4, f"{run}: unknown run or no scores")
        for row in rows:
            check(len(row) == 10 and all(type(x) is int and 0 <= x <= 2 for x in row), f"{run}: scores")
        totals = [sum(row) for row in rows]
        means[run] = mean(totals)
        print(f"{run:16} {totals} → {means[run]:.2f}/20")
    check(set(runs) == set(means), "coverage differs between runs and reviews")
    return means


def review_order(path, records, stopped):
    orders = load(path)
    expected = {project + "-dev": {arm for arm in ("b01", *DEVELOPMENT)
                                   if f"{project}-{arm}" not in stopped}
                for project in REVISIONS}
    check(set(orders) == set(expected), "missing or unexpected panels")
    covered = []
    for panel, assignments in orders.items():
        size = len(expected[panel])
        repeats = 1 if size == 4 else 2
        check(len(assignments) == size * repeats, f"{panel}: wrong number of review sessions")
        members = set(assignments[0])
        project = panel.split("-")[0]
        check(members == {project + "-" + arm for arm in expected[panel]}, f"{panel}: wrong trial set")
        check(len(members) == size and all(len(row) == size and set(row) == members for row in assignments),
              f"{panel}: unequal answers")
        for position in zip(*assignments):
            check(Counter(position) == Counter({m: repeats for m in members}),
                  f"{panel}: unbalanced presentation order")
        comparisons = Counter((a, b) for row in assignments for a, b in zip(row, row[1:]))
        check(len(comparisons) == size * (size - 1) and set(comparisons.values()) == {repeats},
              f"{panel}: unbalanced neighbouring positions")
        check(len({records[name]["project"] for name in members}) == 1, f"{panel}: mixed projects")
        covered.extend(members)
    check(Counter(covered) == Counter(records.keys()), "panel coverage")


def main():
    latest = package_hash(SKILL)
    declared = runpy.run_path(str(SKILL / "scripts/review.py"))["routes"](SKILL)
    expected = declared.get("repository", []) + declared["final"]
    records = [inspect(path, latest, expected) for path in sorted(ROOT.glob("*/*.json"))]
    check(records, "no published traces")
    sessions = Counter(r["session_sha256"] for r in records)
    check(max(sessions.values()) == 1, "session reused")
    groups = defaultdict(list)
    for r in records:
        groups[r["project"]].append(r)
    for project, trials in groups.items():
        check(len({t["revision"] for t in trials}) == 1, f"{project}: project changed")
        check(any(t["package_sha256"] is None for t in trials), f"{project}: baseline missing")

    by_id = {r["run"]: r for r in records}
    check(len(by_id) == len(records), "duplicate run ID")
    transport = ROOT / "request-audit.json"
    audit_transport(transport, by_id)
    known_sessions = set(sessions)
    question_hash = load(transport)["runs"]["owui-v1"]["user"]
    stopped = {stopped_attempt(path, known_sessions, question_hash)
               for path in sorted(ROOT.glob("*-reads.json"))}
    check(not stopped.intersection(by_id), "interrupted run marked complete")
    audit_activations(ROOT / "activation-audit.json", by_id, stopped, latest)
    review_copies(ROOT / "masks.json", by_id)
    pilot_ratings(ROOT / "diagnostics.json", by_id, stopped)
    check(set(by_id) | stopped == {p + "-" + arm for p in REVISIONS
                                   for arm in ("b01", *DEVELOPMENT, *PILOTS)}, "missing pilot")
    check_donor(by_id)
    graded = {k: v for k, v in by_id.items() if k.split("-")[1] not in PILOTS}
    scores(ROOT / "scores.json", graded)
    review_order(ROOT / "orders.json", graded, stopped)


if __name__ == "__main__":
    main()
