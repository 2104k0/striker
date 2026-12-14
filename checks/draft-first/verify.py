#!/usr/bin/env python3
"""Check published ratings, trace digests and usage. No network or third-party packages."""

import argparse
from collections import Counter
from datetime import datetime
import hashlib
from itertools import product
import json
from pathlib import Path
import re
from statistics import mean

import audit
import changes


ROOT = Path(__file__).resolve().parent
PROJECTS = {
    "rg": "3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f",
    "httpx": "e347fb5e93b91f7cf63a575f595f33db8d90fe20",
    "jsb": "b67c47b0530c66e3a15d2c40d6c210f1272a911b",
    "owui": "f8e9e6cef585b4bb83029d717ac4bef47ddb2a28",
}
PILOTS = {
    "v10": "4b0cc0c557fea4a2f96ff0f18c3d6539713ee8d600ab003074b1e774026c343e",
    "v11": "b0eec2c8776ed2fb59636b58df0b2aca869ed8a6733118e9a3941490e8db80ba",
    "v12": "5a1bc8a80cf5ee806d2cb2b52690070f652d67abc0f8f523bc76b7c2ff344a91",
}
MODEL = "deepseek/deepseek-v4.1-flash-1017"
REVIEW = ("Вызови навык striker. Готовый план из предыдущего ответа сохранён в /review/answer.md. "
          "Проверь его карточками и внеси правки только в этот файл. Код проекта не меняй. Покажи итоговый план.")
DIRECT = "Вызови навык striker. Временный файл плана: /review/answer.md. "
# Tool paths are normalized on export, after comparison to the exact launcher path.
# Prompts and scratch_path preserve the dynamic path in the isolated lab.
WORK = "/review/answer.md"
SKILL = audit.SKILL
require = audit.require


def load(path):
    return json.loads(path.read_bytes())


def package_hash(path):
    h = hashlib.sha256()
    for f in sorted(path.rglob("*")):
        if f.is_file() and "__pycache__" not in f.parts:
            h.update(f.relative_to(path).as_posix().encode() + b"\0")
            h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def file_hash(path):
    return audit.digest(path.read_bytes())


def hash_ok(value):
    return bool(re.fullmatch(r"[a-f0-9]{64}", value or ""))


def exam(project):
    folder = ROOT.parent / "architecture" / project if project in {"jsb", "owui"} else ROOT / project
    return (folder / "question.md").read_text(encoding="utf-8").strip()


def usage(r):
    return sum(s["input"] + s["output"] for s in r["steps"])


# A denied glob exposed the name of a nonexistent empty path, not skill content.
# Keep the raw keyword counter. Only these predeclared denials may explain it.
DENIAL = "1a135d70fc8b38ad630bba1ef70c01e9f69840ce39188401fb208fbf7d72d867"
PATH_EVENTS = {
    "rg-b01": (17, "/root/.cargo", ["**/termcolor-*/src/lib.rs", "**/termcolor-*/src/**/*.rs"]),
    "rg-f01-draft": (10, "/", ["**/library/std/src/path.rs", "**/library/std/src/path/**"]),
}


def ordinary_visibility(record, source=None):
    """Check a Plan or plain second pass. Do not equate any keyword with a loaded skill."""
    name = record["run"]
    require(record["skill_in_tools"] == record["after_activation"] == 0 and not record["skill_calls"]
            and record["catalog"] == ["customize-opencode"] and record["package_sha256"] is None,
            f"{name}: skill in ordinary profile")
    visible = record.get("empty_path_disclosure")
    if name in PATH_EVENTS:
        step, path, patterns = PATH_EVENTS[name]
        found = [(s["n"], t.get("path"), t.get("pattern"), t["tool"], t["ok"], t["refusal_sha256"])
                 for s in record["steps"] for t in s["tools"] if "refusal_sha256" in t]
        expected = [(step, path, pattern, "glob", False, DENIAL) for pattern in patterns]
        require(sorted(found) == sorted(expected), f"{name}: missing or changed path refusal")
        evidence = {"after_step": step, "marked_requests": list(range(step + 1, record["requests"] + 1))}
    elif name == "rg-n01" and source and source.get("empty_path_disclosure") and visible:
        require(source["run"] == "rg-f01-draft", f"{name}: different denial history")
        ordinary_visibility(source)
        evidence = {"after_step": 0, "marked_requests": list(range(1, record["requests"] + 1)),
                    "inherited_from": source["run"]}
    else:
        require(not visible and record["observed_striker"] is False and record["skill_in_messages"] == 0,
                f"{name}: unexpected marker")
        return
    require(visible == evidence and record["observed_striker"] is True
            and record["skill_in_messages"] == len(evidence["marked_requests"]) > 0,
            f"{name}: incomplete keyword receipt")


def strict_groups(groups, records, same_history=False):
    """Drop affected histories in addition to the complete, unchanged main analysis."""
    first, draft, review = groups
    keep = [not records[name]["observed_striker"] for name in draft]
    clean = [n for i, n in enumerate(first)
             if not records[n]["observed_striker"] and (not same_history or keep[i])]
    return [clean, *[[n for n, ok in zip(arm, keep) if ok] for arm in (draft, review)]]


# See the isolated OpenCode calendar check in protocol.md. Never discard an observed hash.
PLAN_CLOCK = ("d4edea5b1a3b1085f0fa1412a826a9b1977a7000bb6941d851edc83c2eb072bc",
              "ddec9217ad06447d3430e232fd43c6784891f1b4a2ff7ccc8f8773b75edcf75e")
REVIEW_CLOCK = ("18172ee0830ae675adf35c8846007ab0b37c5235917b09df01746fba72c6749d",
                "fc8122de5ff2461c9c685707686dffc2f45b88a9847b331c166276c6e677322c")


def check_calendar(r):
    """Allow just the prechecked change in the date OpenCode announces."""
    event = r.get("system_date_transition")
    ordinary = r["phase"] in ("control", "draft") or "-n" in r["run"]
    pair = PLAN_CLOCK if ordinary else REVIEW_CLOCK
    digest = r["system_sha256"][0]
    if event is not None:
        require(digest == pair[0] and event["system_sha256"] == [pair[1]]
                and 1 < event["first_request"] <= r["requests"], "Unrecognized date change")
        timestamp = datetime.fromisoformat(event["utc"]).timestamp()
        start = datetime.fromisoformat(r["start_utc"]).timestamp()
        boundary = datetime.fromisoformat("2026-12-14T00:00:00+00:00").timestamp()
        require(start < boundary <= timestamp <= start + r["elapsed_s"] + .002,
                "Invalid date change time")
    if ordinary and digest in pair:
        start = datetime.fromisoformat(r["start_utc"]).timestamp()
        boundary = datetime.fromisoformat("2026-12-14T00:00:00+00:00").timestamp()
        valid = start < boundary if digest == pair[0] else start + r["elapsed_s"] + .002 >= boundary
        require(valid, "Wrong calendar variant for this date")
        return (pair[0],)
    return (digest,)


EXTENSIONS = {"httpx": "2f9a4805cc6bba789392a7ee5c11148e1ac48084",
              "rg": "9f295e425c9b77773f37e446acfcd6354e1e680c"}


def check_timeout(record):
    name = record["run"]
    if re.fullmatch(r"(?:httpx|rg)-(?:[bn]0[34]|f0[34](?:-draft)?)", name):
        require(record.get("registration") == EXTENSIONS[name.split("-")[0]]
                and record.get("request_timeout_ms") == 1200000,
                f"{name}: unregistered extension or wrong timeout")
    else:
        require("registration" not in record and "request_timeout_ms" not in record,
                f"{name}: changed configuration in the original series")


# Exact offline receipts, not an exemption for arbitrary missing calls.
# capture.py independently checks that each interrupted step was empty,
# followed by a new step in the same chat and ultimately a complete stop.
EMPTY_RECOVERIES = {
    # phase, request count including unpriced calls, interrupted positions, final text
    "owui-f14-draft": ("draft", 37, (29,),
                       "df9e092263337aa5a4fd0de8bf1fc75042eaabbf0edaa8aa10256ed7c0dff40c"),
    "pytest-b01": ("control", 41, (31,),
                   "b1e1318a70b9caa4313c6b4acafcc97b93dc1180f1f2f347fefae58899ee222b"),
}


def check_interruption(record):
    """Never turn a recovered, unpriced interruption into a successful model step."""
    name = record["run"]
    if name not in EMPTY_RECOVERIES:
        require("empty_interrupted_steps" not in record, f"{name}: unverified interruption")
        return
    phase, requests, affected, digest = EMPTY_RECOVERIES[name]
    fault = "RemoteProtocolError"
    empty = [{"step": n, "request": n, "type": fault} for n in affected]
    errors = [{"event": "transport_error", "type": fault} for _ in affected]
    require(record["phase"] == phase and record["requests"] == requests
            and len(record["steps"]) == requests - len(affected)
            and record.get("empty_interrupted_steps") == empty
            and record["http_errors"] == errors and record["answer_sha256"] == digest,
            f"{name}: missing or inconsistent interruption receipt")


def validate_trace(r, question, revision, pack, installed):
    check_timeout(r)
    check_interruption(r)
    name = r["run"]
    kind = r["phase"]
    ordinary = kind in {"control", "draft"}
    prefix = DIRECT
    if r.get("launcher"):
        require(kind in {"direct", "review"} and re.fullmatch(r"/review/striker-[a-zA-Z0-9_-]+/answer\.md", r["scratch_path"]),
                f"{name}: dynamic scratch path")
        prefix = prefix.replace(WORK, r["scratch_path"])
        if r["launcher_rc"] != 0 or not r["stdout_matches"]:
            print(f"  warning: {name} did not pass the CLI's strict check")
    expected = question if ordinary else REVIEW if kind == "review" else prefix + question
    if r.get("launcher") and kind == "review":
        expected = expected.replace(WORK, r["scratch_path"])
    require(r["prompt"] == expected, f"{name}: prompt drift")
    require(r["revision"] == revision and r["opencode"] == "1.19.6", f"{name}: setup drift")
    require(r["model"] == MODEL and r["model_evidence"] == [MODEL] and r["temperature"] == 0
            and r["max_tokens"] == 32000, f"{name}: provider settings")
    require(hash_ok(r["session_sha256"]) and len(r["system_sha256"]) == 1
            and all(hash_ok(h) for h in r["user_sha256"] + r["system_sha256"]), f"{name}: digests")
    check_calendar(r)
    require(len(r["user_sha256"]) == (2 if kind == "review" else 1), f"{name}: unexpected messages")
    require(r["agent"] == ("plan" if ordinary else "review"), f"{name}: agent")
    allowed = {"read", "glob", "grep", "skill"} | (set() if ordinary else audit.WRITE)
    require(r["tools"] == sorted(allowed), f"{name}: provider tools")
    audit.catalog(r["catalog"], not ordinary)
    require(r["package_sha256"] == (None if ordinary else pack), f"{name}: package")
    if not ordinary:
        require(r["observed_striker"] is True, f"{name}: observed skill")
    if ordinary:
        ordinary_visibility(r)
        require(r["initial_messages"] == 2 and r["prior_tool_calls"] == 0, f"{name}: extra context")
    steps = r["steps"]
    require(steps and r["requests"] == len(steps) + len(r["http_errors"]), f"{name}: request count")
    require(steps[-1]["end"] == "stop" and not steps[-1]["tools"], f"{name}: incomplete text")
    calls = []
    for i, step in enumerate(steps, 1):
        require(step["n"] == i and step["end"] == ("stop" if i == len(steps) else "tool-calls"),
                f"{name}: step order")
        require(all(type(step[k]) is int and step[k] >= 0 for k in ("input", "output", "cached"))
                and step["cached"] <= step["input"], f"{name}: usage")
        for t in step["tools"]:
            tool, ok, path = t["tool"], t["ok"], t.get("path", "")
            require(tool in allowed, f"{name}: unexpected tool")
            if ordinary:
                require(tool != "skill" and "@skill/" not in path and path != WORK,
                        f"{name}: draft access to skill or review file")
            if tool == "skill":
                if ok:
                    require(t["name"] == "striker" and hash_ok(t["body_sha256"]), f"{name}: wrong skill")
                    if pack == installed:
                        body = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
                        require(audit.digest(body) == t["body_sha256"], f"{name}: changed skill body")
                calls.append((i, "skill", "", ok))
            elif tool in audit.WRITE:
                require(not ok or path == WORK, f"{name}: off-target edit")
                calls.append((i, tool, path, ok))
            elif path.startswith("@skill/"):
                key = path.removeprefix("@skill/references/")
                if ok and t.get("sha256"):
                    require(tool == "read" and hash_ok(t["sha256"]) and key in audit.card_routes(SKILL),
                            f"{name}: card")
                    if pack == installed:
                        require(file_hash(SKILL / "references" / key) == t["sha256"], f"{name}: card changed")
                    calls.append((i, "card", key, True))
                else:
                    calls.append((i, "directory", key, ok))
            elif path == WORK:
                calls.append((i, "draft", path, ok))
            else:
                calls.append((i, "source", path, ok))
    if ordinary:
        return None
    marks = [i for i, t, _, ok in calls if t == "card" and ok]
    activated = [i for i, t, _, ok in calls if t == "skill" and ok]
    require(r["skill_calls"] == ["striker"] * len(activated), f"{name}: activation receipt")
    require(0 <= r["after_activation"] <= r["requests"] and 0 < r["skill_in_messages"] <= r["requests"],
            f"{name}: unexpected activation metadata")
    info = audit.trace_metrics(calls, audit.card_routes(SKILL))
    info["active_first"] = bool(len(activated) == 1 and marks and activated[0] < marks[0])
    snapshots = r["snapshots"]
    require(snapshots and snapshots[0]["sha256"] == r["draft_sha256"]
            and snapshots[-1]["sha256"] == r["saved_sha256"], f"{name}: missing file evidence")
    require(all(hash_ok(s["sha256"]) and 0 <= s["n"] <= len(steps) and s["bytes"] > 0
                for s in snapshots), f"{name}: invalid snapshot")
    require(all(a["n"] <= b["n"] and a["sha256"] != b["sha256"]
                for a, b in zip(snapshots, snapshots[1:])), f"{name}: snapshot order")
    if kind == "review":
        require(snapshots[0]["n"] == 0 and snapshots[0]["cause"] == "plan", f"{name}: initial snapshot")
    info["saved_first"] = bool(marks and snapshots[0]["n"] < marks[0]
                               and all(s["n"] > marks[0] for s in snapshots[1:]))
    reads = [(s["n"], t) for s in steps for t in s["tools"]
             if t["tool"] == "read" and t["ok"] and t.get("path") == WORK]
    writes = [i for i, t, _, ok in calls if t in audit.WRITE and ok]
    early = [i for i in writes if marks and i <= marks[0]]
    expected_early = [] if kind == "review" else [snapshots[0]["n"]]
    info["saved_first"] = info["saved_first"] and early == expected_early
    if kind == "direct":
        initial_write = next((t for s in steps for t in s["tools"] if t["tool"] in audit.WRITE and t["ok"]), {})
        require(initial_write.get("content_sha256") == r["draft_sha256"], f"{name}: direct write mismatch")
    def full_read(label, in_window):
        candidates = [t for n, t in reads if in_window(n)]
        return (any(label in t.get("matches", []) for t in candidates)
                or audit.complete(t["ranges"][label] for t in candidates if label in t.get("ranges", {})))

    info["read_original"] = bool(marks and full_read("before", lambda n: snapshots[0]["n"] < n < marks[0]))
    info["read_updated"] = full_read("after", lambda n: n > max(marks + writes, default=0))
    info["changes"] = len(snapshots) - 1
    return info


def validate_pair(before, after):
    name = after["run"]
    require(before["phase"] == "draft" and after["phase"] == "review", f"{name}: pair roles")
    require(before["session_sha256"] == after["session_sha256"], f"{name}: changed session")
    require(before["answer_sha256"] == after["draft_sha256"], f"{name}: not the original text")
    require(before["run"] == name + "-draft"
            and all(before[k] == after[k] for k in ("project", "revision", "model", "temperature")),
            f"{name}: mismatched draft")
    expected = sum(len(s["tools"]) for s in before["steps"])
    require(after["initial_messages"] > 3 and after["prior_tool_calls"] == expected and expected > 0,
            f"{name}: prior tool count differs")
    require(datetime.fromisoformat(before["start_utc"]).timestamp() + before["elapsed_s"]
            <= datetime.fromisoformat(after["start_utc"]).timestamp() + .002, f"{name}: overlapping review")


def profile(name, raw):
    calls = raw["steps"]
    sources = sum(t["ok"] and t["tool"] in {"grep", "glob", "read"}
                  and not t.get("path", "").startswith(("@skill/", WORK)) for s in calls for t in s["tools"])
    return f"{name:20} {len(calls):>3} calls {usage(raw):>10} tokens {sources:>3} project tools"


def inspect_run(path, installed, frozen):
    r = load(path)
    name = r["run"]
    project, tag = name.split("-", 1)
    require(path.parent.name == r["project"] == project and path.stem == tag, f"{name}: path")
    require(re.fullmatch(r"(?:[dfbvsx][0-9]+)(?:-draft)?", tag), f"{name}: tag")
    phase = ("draft" if tag.endswith("-draft") else "control" if tag[0] in "bd"
             else "direct" if tag[0] == "s" else "review")
    require(r["phase"] == phase, f"{name}: phase")
    pack = PILOTS[tag] if phase == "review" and tag.startswith("v") else frozen
    if phase == "direct" and tag.startswith("s1"):
        pack = PILOTS["v" + tag[1:]]
    info = validate_trace(r, exam(project), PROJECTS[project], pack, installed)
    answer = path.with_suffix(".md")
    if info is not None:
        require(file_hash(answer) == r["saved_sha256"], f"{name}: saved plan changed")
        changes.checked_versions(path, r)
        draft = path.with_name(tag + ("-before.md" if phase == "direct" else "-draft.md"))
        lengths = {label: len(audit.lines(file.read_text(encoding="utf-8")))
                   for label, file in (("before", draft), ("after", answer))}
        for s in r["steps"]:
            for t in s["tools"]:
                for label, (a, b, total) in t.get("ranges", {}).items():
                    require(t["tool"] == "read" and t["ok"] and t["path"] == WORK
                            and total == lengths[label] and 1 <= a <= b <= total, f"{name}: invalid read range")
        if phase == "direct":
            require(file_hash(path.with_name(tag + "-before.md")) == r["draft_sha256"],
                    f"{name}: initial write changed")
        require(r["chat_matches"] == (r["saved_sha256"] == r["answer_sha256"]), f"{name}: chat comparison")
        if not r["chat_matches"]:
            answer = path.with_name(tag + "-chat.md")
    require(file_hash(answer) == r["answer_sha256"], f"{name}: response changed")
    text = profile(name, r)
    if info:
        text += (f"  {info['cards']}/{info['card_turns']} cards/turns {info['changes']} file changes"
                 f"  review after draft={info['saved_first']}  exact chat={r['chat_matches']}")
        flags = ["active_first", "read_before_cards", "saved_first", "ordered", "isolated", "read_original", "read_updated"]
        for flag in flags:
            if not info[flag]:
                print(f"  warning: {name} did not meet {flag}")
    print(text)
    return r


SERIES = {"confirm", "second", "long", "again"}
SUPPLEMENT = {"second", "again"}


def slots(project, phase):
    """IDs in the original randomisation, before documented missing results."""
    if phase in SERIES:
        extension = phase in {"long", "again"}
        require(not extension or project in EXTENSIONS, "Extension not registered for this project")
        suffixes = ("03", "04") if extension else ("01", "02")
        reviewed = ["f" + number for number in suffixes]
        if phase in SUPPLEMENT:
            controls = ["n" + number for number in suffixes]
        elif project in {"jsb", "owui"}:
            controls = ["b02", "b03"]
        else:
            controls = ["b" + number for number in suffixes]
    else:
        controls, reviewed = ["d01"], [phase]
    drafts = [s + ("-before" if s.startswith("s") else "-draft") for s in reviewed]
    return [[project + "-" + tag for tag in group] for group in (controls, drafts, reviewed)]


def omissions(project, phase):
    """One failed draft blocks both rereviews, never a later series."""
    if phase not in SERIES:
        return {}
    skipped = {}
    controls, drafts, reviews = slots(project, phase)
    stopped_ids = {f.stem for f in (ROOT / "stopped").glob(project + "-*.json")}
    for c, d, r in zip(controls, drafts, reviews):
        if c in stopped_ids:
            skipped[c] = c
        if d in stopped_ids:
            skipped[d] = skipped[r] = d
            if phase in SUPPLEMENT:
                skipped[c] = d
    return skipped


def conditions(project, phase):
    skipped = omissions(project, phase)
    return [[name for name in arm if name not in skipped] for arm in slots(project, phase)]


def validate_ratings(rows, names, records, omitted=None):
    omitted = omitted or {}
    require(not (set(omitted) & set(records)), "Existing text cannot be omitted")
    members = set(names) | set(omitted)
    n = len(names) + len(omitted)
    require(n in {3, 6} and len(rows) == n, "Missing reviewer")
    result = {name: [] for name in names}
    orders = []
    for row in rows:
        order = [item["run"] for item in row]
        require(len(order) == n and set(order) == members, "Wrong members")
        orders.append(order)
        for item in row:
            name = item["run"]
            if name in omitted:
                require(item == {"run": name, "omitted": omitted[name]}, f"{name}: invalid empty slot")
                continue
            r = records[name]
            require(item["sha256"] == r.get("saved_sha256", r["answer_sha256"]),
                    f"{name}: rating for different text")
            scores = item["grades"]
            require(len(scores) == 10 and all(type(x) is int and 0 <= x <= 2 for x in scores),
                    f"{name}: invalid grade")
            result[name].append(scores)
    require(all(set(col) == members for col in zip(*orders)), "Unbalanced positions")
    if n == 6:
        adj = Counter((a, b) for order in orders for a, b in zip(order, order[1:]))
        require(len(adj) == n * (n - 1) and set(adj.values()) == {1}, "Unbalanced neighbours")
    else:
        require(all(orders[i] == orders[i-1][1:] + orders[i-1][:1] for i in (1, 2)), "Non-cyclic pilot")
    return result


def summarize(grades, records, groups):
    means = {k: mean(sum(row) for row in v) for k, v in grades.items()}
    c, d, r = groups
    t = [sum(usage(records[name]) for name in group) for group in groups]
    if c and not d and not r:
        return {
            "means": [mean(means[name] for name in c), None, None], "tokens": t,
            "counts": list(map(len, groups)), "per_plan": [t[0] / len(c), None, None],
            "relative": None, "pair_gains": [], "alternatives": [],
        }
    require(all(groups) and len(d) == len(r), "Missing control or unmatched revision")
    v = [mean(means[name] for name in group) for group in groups]
    complete = t[2] if records[r[0]]["phase"] == "direct" else t[1] + t[2]
    return {
        "means": v, "tokens": [t[0], t[1], complete],
        "counts": list(map(len, groups)),
        "per_plan": [t[0] / len(c), t[1] / len(d), complete / len(r)],
        "relative": v[2] / v[0] - 1 if v[0] else None,
        "pair_gains": [means[rev] - means[first] for first, rev in zip(d, r)],
        "alternatives": [means[y] - means[x] for x, y in product(c, r)],
    }


def counts(values):
    """Wins, ties and losses; do not turn numerical noise into a win."""
    wins = sum(x > 1e-8 for x in values)
    ties = sum(abs(x) <= 1e-8 for x in values)
    return wins, ties, len(values) - wins - ties


def one_run(rows):
    """Each project contributes one control and one revision, without pairing them."""
    values = [mean(combo) for combo in product(*(s["alternatives"] for s in rows))]
    target = mean(s["means"][2] - s["means"][0] for s in rows)
    require(abs(mean(values) - target) < 1e-8, "Combination arithmetic")
    return values


def combined(rows):
    c, d, r = (mean(col) for col in zip(*(s["means"] for s in rows)))
    costs = [sum(col) for col in zip(*(s["tokens"] for s in rows))]
    alternatives = one_run(rows)
    unit = [mean(col) for col in zip(*(s["per_plan"] for s in rows))]
    if any(len(set(s["counts"])) != 1 for s in rows):
        print("Incomplete, descriptive only. Counts by group:", [s["counts"] for s in rows])
    count, ties, losses = counts(alternatives)
    print(f"C={c:.3f}, D={d:.3f}, R={r:.3f}/20; R-C={r-c:+.3f} ({100*(r/c-1):+.2f}%); "
          f"R-D={r-d:+.3f}; tokens={costs}; equal-weight tokens per completed plan {unit[2]/unit[0]:.3f}x")
    print(f"One-run combinations (not confidence): {count} better, {ties} tied, "
          f"{losses} worse; {min(alternatives):+.3f} to {max(alternatives):+.3f}")


def stopped(path):
    r = load(path)
    name = r["run"]
    require(name == path.stem and r["project"] in PROJECTS
            and r["revision"] == PROJECTS[r["project"]] and r["prompt"] == exam(r["project"]),
            f"{name}: stopped setup")
    require(r["agent"] == "plan" and not r["completed_answer"] and not r["observed_striker"]
            and r["skill_in_messages"] == r["skill_in_tools"] == 0 and r["temperature"] == 0
            and r["catalog"] == ["customize-opencode"] and r["model"] == MODEL, f"{name}: interrupted controls")
    if r.get("reason") == "repeated_read_groups":
        groups = r["group_digests"]
        repeated = r["identical_groups"]
        files, steps = r["files"], r["steps"]
        fingerprint = audit.digest(json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
        require(r["rule_commit"] == "39e096a8c908960bafc4613175468e3de626dcdf"
                and len(groups) == r["detected_step"] <= len(steps) and 150 <= repeated <= len(groups)
                and all(g == fingerprint for g in groups[-repeated:])
                and (len(groups) == repeated or groups[-repeated-1] != fingerprint),
                f"{name}: repeated group evidence")
        require(len({t[0] for t in files}) >= 2 and files == sorted(files)
                and all(1 <= lo <= hi and hash_ok(a) and hash_ok(b) for _, lo, hi, a, b in files),
                f"{name}: invalid read signatures")
        require(r["requests"] == r["completed_calls"] + r["unknown_usage"] and r["unknown_usage"] >= 0
                and r["completed_calls"] == len(steps)
                and [s["n"] for s in steps] == list(range(1, len(steps) + 1))
                and all(0 <= s["cached"] <= s["input"] and s["output"] >= 0 for s in steps)
                and all(sum(s[k] for s in steps) == r[k] for k in ("input", "output", "cached")),
                f"{name}: invalid partial usage")
        print(f"{name}: {repeated} identical groups; no answer, {usage(r)} known tokens")
        return r
    if r.get("reason") == "request_timeout":
        steps = r["steps"]
        require(r["exit_status"] != 0 and r["opencode_error"] == "The operation timed out."
                and r["request_timeout_ms"] == 420000 and r["failed_request_s"] >= 419
                and r["requests"] == r["completed_calls"] + 1 == len(steps) + 1
                and r["unknown_usage"] == 1, f"{name}: timeout evidence")
        require([s["n"] for s in steps] == list(range(1, len(steps) + 1))
                and all(0 <= s["cached"] <= s["input"] and s["output"] >= 0 for s in steps)
                and all(sum(s[k] for s in steps) == r[k] for k in ("input", "output", "cached")),
                f"{name}: invalid partial usage")
        print(f"{name}: no answer, request timed out, {usage(r)} known tokens")
        return r
    require(r["rule_commit"] == "153f0ad236c3d023c3b4d05e4a7149c5de9e3267"
            and r["requests"] == r["completed_calls"] + r["unknown_usage"] and r["unknown_usage"] >= 0
            and 0 <= r["cached"] <= r["input"] and r["output"] > 0, f"{name}: rule or usage")
    rows = r["ranges_first_last_new"]
    seen = set()
    for a, b, unseen in rows:
        require(1 <= a <= b <= r["file_lines"], f"{name}: range outside file")
        lines = set(range(a, b + 1))
        require(unseen == len(lines - seen), f"{name}: incorrect coverage")
        seen.update(lines)
    require(len(seen) == r["lines_seen"], f"{name}: incorrect total coverage")
    same, repeat, end = r["identical"], r["no_new_lines"], r["final_read"]
    require((same >= 100 or repeat >= 200) and 1 <= same <= end <= len(rows) and 0 <= repeat <= end,
            f"{name}: premature stop")
    require(all(row[-1] == 0 for row in rows[end-repeat:end])
            and all(row[:2] == rows[end-1][:2] for row in rows[end-same:end]), f"{name}: incorrect streak")
    print(f"{name}: no answer, {same} identical, {repeat} reads without new lines, "
          f"{r['input'] + r['output']} known tokens")
    return r


def ledger(projects, phase, records, stopped_runs):
    """Count actual calls once, even for an incomplete block or repeated assessments."""
    names = {name for p in projects for group in slots(p, phase) for name in group}
    absent = {name for p in projects for name in omissions(p, phase)}
    require(not (records.keys() & stopped_runs.keys()), "A run cannot both finish and stop")
    receipts = {run for p in projects for run in omissions(p, phase).values()}
    require((records.keys() | absent) >= names and stopped_runs.keys() >= receipts,
            "Unaccounted plan or attempt")
    finished = [records[n] for n in names & records.keys()]
    failed = [stopped_runs[n] for n in names & stopped_runs.keys()]
    successful = [s for run in finished for s in run["steps"]]
    result = {k: sum(s[k] for s in successful) + sum(r[k] for r in failed)
              for k in ("input", "cached", "output")}
    result["known"] = result["input"] + result["output"]
    result["calls_with_usage"] = len(successful) + sum(r["completed_calls"] for r in failed)
    result["calls_unknown"] = (sum(len(r["http_errors"]) for r in finished)
                               + sum(r["unknown_usage"] for r in failed))
    result["finished"] = len(finished)
    result["stopped"] = len(failed)
    result["not_started"] = len(names) - len(finished) - len(failed)
    return result


def pilot_totals(groups, grades, ordered):
    # Three unweighted assessments per text, before rounding. One point in
    # the pooled six-reviewer sum = 1/6 on the two-project mean scale.
    c, d, r = (grades[name] for (name,) in groups)
    return {
        "C": sum(map(sum, c)), "D": sum(map(sum, d)), "R": sum(map(sum, r)),
        "core": sum(sum(row[2:8]) for row in r), "route": ordered,
    }


def choose_pilot(results):
    """Apply the registered gates, not a highest-percentage heuristic."""
    projects = ("jsb", "owui")
    eligible = {}
    for version in PILOTS:
        rows = [results.get(p + "-" + version) for p in projects]
        if not all(rows):
            continue
        if not all(x["route"] and x["R"] >= x["D"] for x in rows):
            continue
        totals = {k: sum(x[k] for x in rows) for k in ("C", "D", "R", "core")}
        if totals["R"] > max(totals["D"], totals["C"]):
            eligible[version] = totals

    candidates = [v for v in ("v10", "v11") if v in eligible]
    incumbent = max(candidates, key=lambda v: (eligible[v]["R"] - eligible[v]["D"], v == "v11"),
                    default=None)
    if "v12" not in eligible:
        return incumbent
    if not incumbent:
        return "v12"
    challenger, current = eligible["v12"], eligible[incumbent]
    # At least 0.5 on the two-project mean, no task loses more than 1,
    # and no decline in the pooled architecture/correctness/testing scores.
    if (challenger["R"] - current["R"] >= 3 and challenger["core"] >= current["core"]
            and all(results[p + "-v12"]["R"] >= results[p + "-" + incumbent]["R"] - 3
                    for p in projects)):
        return "v12"
    return incumbent


def main(pilots_only=False):
    installed = package_hash(SKILL)
    freeze = load(ROOT / "freeze.json") if (ROOT / "freeze.json").exists() else None
    if freeze:
        require(installed == freeze["package_sha256"], "Installed package differs from frozen package")
        boundary = datetime.fromisoformat(freeze["recorded_utc"])
        if not pilots_only:
            require(set(PROJECTS) == {"jsb", "owui", "rg", "httpx"}, "Missing new projects")
    records, sessions = {}, set()
    for project in PROJECTS:
        systems, prompts = set(), set()
        for path in sorted((ROOT / project).glob("*.json")):
            if pilots_only and path.stem.startswith(("b", "f", "x")):
                continue
            r = inspect_run(path, installed, installed if freeze else None)
            name, when = r["run"], datetime.fromisoformat(r["start_utc"])
            require(name not in records, f"{name}: duplicate")
            if freeze:
                after = project in {"rg", "httpx"} or path.stem[0] in "fx" or path.stem.startswith("s0")
                require((when > boundary) is after, f"{name}: wrong freeze side")
            if r["phase"] != "review":
                require(r["session_sha256"] not in sessions, f"{name}: reused session")
                sessions.add(r["session_sha256"])
            if r["phase"] in {"draft", "control"}:
                systems.add(check_calendar(r))
                prompts.add(tuple(r["user_sha256"]))
            records[name] = r
        require(len(prompts) <= 1 and len(systems) <= 1, f"{project}: initial conditions changed")
    stopped_runs = {}
    for path in sorted((ROOT / "stopped").glob("*.json")):
        r = stopped(path)
        stopped_runs[r["run"]] = r
        require(r["run"] not in records and r["session_sha256"] not in sessions, "Stopped trial reused")
        sessions.add(r["session_sha256"])
    for name, r in list(records.items()):
        if r["phase"] == "direct":
            records[name + "-before"] = {"answer_sha256": r["draft_sha256"],
                                         "steps": r["steps"][:r["snapshots"][0]["n"]], "phase": "before"}
        if r["phase"] == "review":
            validate_pair(records[name + "-draft"], r)
    panels, pilots, strict = {}, {}, {}
    seen = set()
    for path in sorted((ROOT / "ratings").glob("*.json")):
        project, phase = path.stem.split("-")
        if pilots_only and phase in {"confirm", "x01", "long"}:
            continue
        groups = conditions(project, phase)
        names = sum(groups, [])
        grades = validate_ratings(load(path), names, records, omissions(project, phase))
        summary = summarize(grades, records, groups)
        panels[path.stem] = summary
        if phase == "confirm":
            clean = strict_groups(groups, records)
            if all(clean):
                strict[project] = summarize(grades, records, clean)
                if clean != groups:
                    print(project, "only controls and drafts with zero markers:", clean, strict[project]["means"])
        if phase in PILOTS:
            after = records[groups[-1][0]]
            flags = validate_trace(after, exam(project), PROJECTS[project], PILOTS[phase], installed)
            ok = all(flags[k] for k in ("active_first", "ordered", "isolated", "saved_first", "read_original"))
            pilots[path.stem] = pilot_totals(groups, grades, ok)
        seen.update(names)
        print(f"{path.stem:20}", " → ".join("—" if v is None else f"{v:.3f}" for v in summary["means"]),
              "paired gains:", [round(v, 3) for v in summary["pair_gains"]])
    require(seen == set(records), "Ratings do not cover the runs")
    selected = choose_pilot(pilots)
    if freeze:
        for project, version in product(("jsb", "owui"), PILOTS):
            key = project + "-" + version
            require(key in pilots or (ROOT / "stopped" / (key + "-draft.json")).exists(),
                    f"{key}: no pilot assessment or documented non-completion")
        require(selected and freeze["selected"] == selected and PILOTS[selected] == installed,
                "Package does not match the predeclared selection")
        print("Verified pilot selection:", selected)
    if freeze and not pilots_only:
        print("Primary, including failed attempts:", ledger(PROJECTS, "confirm", records, stopped_runs))
        eligible = [p for p in PROJECTS if all(panels[p + "-confirm"]["counts"])]
        print("Primary comparison missing:", sorted(set(PROJECTS) - set(eligible)))
        for title, subset in (("All", PROJECTS), ("New", ("rg", "httpx"))):
            projects = [p for p in subset if p in eligible]
            print(title, "with completed comparisons:", projects)
            if not projects:
                continue
            combined([panels[p + "-confirm"] for p in projects])
            print(title, "excluding path disclosures:")
            if set(projects) <= strict.keys():
                combined([strict[p] for p in projects])
            else:
                print("Unavailable: an arm has no eligible text.")
        for p in EXTENSIONS:
            key = p + "-long"
            if key not in panels:
                print(key, "not available")
                continue
            print("Separate extension (not pooled):", p, ledger([p], "long", records, stopped_runs))
            if all(panels[key]["counts"]):
                combined([panels[key]])
            else:
                print("Unavailable: an arm has no eligible text.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilots-only", action="store_true", help="Skip the independent series and x01")
    main(parser.parse_args().pilots_only)
