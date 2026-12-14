"""Audit the preregistered transfer trials offline. Python 3.10+, Git, no network."""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "draft-first"))
import verify as v

require = v.require
FREEZE = v.load(ROOT / "freeze.json")
PROJECTS = v.load(ROOT / "projects.json")
REGISTRATION = "8353b90608d6a7fd71ebb7315b7f38f146e792c5"
LAUNCHER = "4b6d9e76d0f27a0bb0beeb27fab746c472f5b819"
SCRIPTS = {
    "capture.py": "61c3631e7bc82cddd1662b03bbe25e1cca74c423e4a659ec66e506175779e7b9",
    "run_opencode.py": "5ea2285ff456b437eb4545ce9496d376c42cd405e9994ced4d03a905473f6ee5",
    "audit.py": "82a38773cab56d3027dd61aea0741e53a2e9f2491d0a7c11c73e435658cd5782",
}
TAG = {"control": "b{}", "draft": "f{}-draft", "review": "f{}"}
NUMBERS = ("01", "02")


def reconstruct(tmp):
    """Restore exactly the selected package in a disposable folder."""
    for name, expected in SCRIPTS.items():
        require(v.file_hash(v.ROOT / name) == expected, f"CLI changed: {name}")
    require(FREEZE["launcher_revision"] == LAUNCHER, "Launcher revision drift")
    require(v.package_hash(v.SKILL) == v.PILOTS["v11"], "Not the frozen v11 source")
    require(FREEZE["selected"] in {"v11", "v16"}, "Unregistered candidate")
    require(len(PROJECTS) == 2 and not PROJECTS.keys() & v.PROJECTS.keys(), "Need two new projects")
    require(re.fullmatch(r"[0-9a-f]{40}", REGISTRATION), "Registration not pinned")
    dest = Path(tmp) / "striker"
    shutil.copytree(v.SKILL, dest, ignore=shutil.ignore_patterns("__pycache__"))
    if FREEZE["selected"] == "v16":
        patch = ROOT.parent / "focus" / "v16.patch"
        subprocess.run(["git", "apply", str(patch)], cwd=tmp, check=True)
    require(v.package_hash(dest) == FREEZE["package_sha256"], "Package drift")
    require(len(v.audit.card_routes(dest)) == 14 and v.audit.card_routes(dest) == v.audit.card_routes(v.SKILL),
            "Route changed")
    return dest


def question(p):
    data = PROJECTS[p]
    require(re.fullmatch("[0-9a-f]{40}", data["commit"]), "Revision not pinned")
    for kind in ("question", "rubric"):
        require(v.file_hash(ROOT / p / (kind + ".md")) == data[kind + "_sha256"], f"{p}: changed {kind}")
    return (ROOT / p / "question.md").read_text(encoding="utf-8").strip()


def inspect(p, number, phase, candidate):
    require(p in PROJECTS and number in NUMBERS and phase in TAG, "Unknown slot")
    tag = TAG[phase].format(number)
    name = p + "-" + tag
    r = v.load(ROOT / p / (tag + ".json"))
    require((r["run"], r["project"], r["phase"]) == (name, p, phase), f"{name}: assignment")
    metrics = v.validate_trace(r, question(p), PROJECTS[p]["commit"], FREEZE["package_sha256"],
                               v.package_hash(v.SKILL))
    answer = ROOT / p / (tag + ".md")
    if phase == "review":
        require(r.get("launcher") is True, f"{name}: CLI not exercised")
        body = (candidate / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
        draft = ROOT / p / (TAG["draft"].format(number) + ".md")
        edits = v.load(ROOT / "changes" / (name + ".json"))
        snapshots = v.changes.replay(draft.read_bytes().decode("utf-8"), edits, r["snapshots"])
        require(snapshots[-1].encode("utf-8") == answer.read_bytes(), f"{name}: final applied edit")
        require(v.file_hash(answer) == r["saved_sha256"], f"{name}: saved file")
        lengths = {label: len(v.audit.lines(s)) for label, s in (("before", snapshots[0]), ("after", snapshots[-1]))}
        for step in r["steps"]:
            for t in step["tools"]:
                if t["ok"] and t["tool"] == "skill":
                    require(t["body_sha256"] == v.audit.digest(body), f"{name}: different skill")
                if t["ok"] and t.get("sha256"):
                    path = t["path"]
                    require(t["tool"] == "read" and path.startswith("@skill/references/"), f"{name}: card path")
                    key = path.removeprefix("@skill/references/")
                    require(key in v.audit.card_routes(candidate)
                            and v.file_hash(candidate / "references" / key) == t["sha256"], f"{name}: changed card")
                for label, (a, b, total) in t.get("ranges", {}).items():
                    require(t["tool"] == "read" and t["ok"] and t["path"] == v.WORK
                            and total == lengths[label] and 1 <= a <= b <= total, f"{name}: invalid read")
        require(r["chat_matches"] == (r["saved_sha256"] == r["answer_sha256"]), f"{name}: chat")
        if not r["chat_matches"]:
            answer = ROOT / p / (tag + "-chat.md")
    else:
        require(not r.get("launcher") and not r["observed_striker"], f"{name}: not independent")
    require(v.file_hash(answer) == r["answer_sha256"], f"{name}: text changed")
    return r, metrics


def validate_invocation(c, d, r, metrics):
    """An exposed, out of order or unsuccessful CLI run cannot establish a quality gain."""
    v.validate_pair(d, r)
    name = r["run"]
    expected = {"group": name, "request_timeout_ms": 1200000, "registration": REGISTRATION,
                "launcher_revision": LAUNCHER}
    require(c["run"] == name.replace("-f", "-b") and c["phase"] == "control", "Wrong control")
    require(c["comparison"] == d["comparison"] == r["comparison"] == expected, f"{name}: launcher setup")
    require(c["session_sha256"] != d["session_sha256"], f"{name}: control shared the draft session")
    for key in ("prompt", "user_sha256", "temperature", "agent", "tools", "revision", "max_tokens",
                "model", "model_evidence", "opencode", "catalog", "project"):
        require(c[key] == d[key], f"{name}: different Plan {key}")
    require(v.check_calendar(c) == v.check_calendar(d), f"{name}: Plan system message changed")
    # Plan attaches its read-only reminder. In Review both user strings are plain JSON values.
    prompts = [v.audit.digest(json.dumps(s, ensure_ascii=False)) for s in (c["prompt"], r["prompt"])]
    require(r["user_sha256"] == prompts, f"{name}: unexpected prompt in the continuation")
    end_c = v.datetime.fromisoformat(c["start_utc"]).timestamp() + c["elapsed_s"]
    start_d = v.datetime.fromisoformat(d["start_utc"]).timestamp()
    require(end_c <= start_d + .002, f"{name}: overlapping control")
    return (all(metrics[k] for k in ("active_first", "ordered", "isolated", "saved_first", "read_original",
                                    "read_updated", "read_before_cards")) and metrics["cards"] == 14
            and metrics["card_turns"] == 14 and metrics["changes"] > 0
            and r["launcher_rc"] == 0 and r["stdout_matches"] is True)


def approved(results):
    """Integer points: 2 equal-size panels × 6 graders × 2 examples. No rounded percentages."""
    if set(results) != set(PROJECTS) or len(results) != 2:
        return False
    if not all(row and row["strict"] and row["totals"][2] >= row["totals"][0] for row in results.values()):
        return False
    c, d, r = map(sum, zip(*(row["totals"] for row in results.values())))
    kc, kd, kr = map(sum, zip(*(row["core"] for row in results.values())))
    return c > 0 and 10 * r >= 11 * c and r > d and kr > max(kc, kd)


def panel(p, candidate, sessions):
    seen, strict, checks = {}, [], {}
    for i in NUMBERS:
        (c, _), (d, _), (r, metrics) = [inspect(p, i, stage, candidate) for stage in TAG]
        strict.append(validate_invocation(c, d, r, metrics))
        checks[r["run"]] = metrics, strict[-1]
        for item in (c, d):
            sid = item["session_sha256"]
            require(sid not in sessions, "Reused Plan session")
            sessions.add(sid)
        for item in (c, d, r):
            seen[item["run"]] = item
            print(v.profile(item["run"], item))
        print(p, i, "cards", metrics["cards"], "saves", metrics["changes"], "strict CLI", strict[-1],
              "exact chat", r["chat_matches"])
    grades = v.validate_ratings(v.load(ROOT / "ratings" / (p + "-transfer.json")), list(seen), seen)
    groups = [[p + "-" + tag.format(i) for i in NUMBERS] for tag in TAG.values()]
    def sums(span):
        return [sum(sum(row[span]) for n in g for row in grades[n]) for g in groups]
    totals, core = sums(slice(None)), sums(slice(2, 8))
    for label, numbers in (("total", totals), ("core", core)):
        print(p, label, "C/D/R", [round(n / 12, 4) for n in numbers],
              "R-C and R-D", [round((numbers[2]-n) / 12, 4) for n in numbers[:2]])
    for g in groups:
        print(p, "means", {n: round(v.mean(map(sum, grades[n])), 4) for n in g})
    for a, b in zip(groups[1], groups[2]):
        paired = [sum(y) - sum(x) for x, y in zip(grades[a], grades[b])]
        print(b, "R-D by judge", paired, "mean", round(v.mean(paired), 4))
    costs = [sum(v.usage(seen[n]) for n in g) for g in groups]
    print(p, "tokens C,D,R-only", costs, "times C", round(sum(costs[1:]) / costs[0], 4))
    return dict(strict=all(strict), totals=totals, core=core, costs=costs,
                entries=seen, grades=grades, checks=checks)


def main():
    with tempfile.TemporaryDirectory() as work:
        candidate = reconstruct(work)
        sessions = set()
        results = {p: panel(p, candidate, sessions) for p in PROJECTS}
    for k in ("totals", "core", "costs"):
        a, b, c = map(sum, zip(*(r[k] for r in results.values())))
        if k != "costs":
            print(k, "C/D/R", [round(n / 24, 4) for n in (a, b, c)], "R vs C %", round(100 * (c/a - 1), 4))
        else:
            print("tokens C,D,R-only", a, b, c, "total", a + b + c, "times C", round((b + c) / a, 4))
    print("Passes transfer gate:", approved(results))


if __name__ == "__main__":
    main()
