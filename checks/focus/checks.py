"""Reproduce the same-draft candidate same-draft decision offline with Python 3.10+ and Git."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "draft-first"))
import verify as v

require = v.require
CANDIDATES = {
    "13": "a37d4548ffb189147b6c9e5bf0dbb41c3875a6783623404bcb2de1a649fd0646",
    "14": "2c167a3dd887a61dd46f8b5688c4c853d76ae7fa2c6a551637659bcdd1974b77",
}
REGISTRATION = "6f6631bb98440219a3bb1f9850b8396970190e33"


@contextmanager
def packages(number="13"):
    """Build the candidate from frozen v11. Never write into a checkout."""
    active = v.SKILL
    require(v.package_hash(active) == v.PILOTS["v11"], "Missing original v11 baseline")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "striker"
        shutil.copytree(active, folder, ignore=shutil.ignore_patterns("__pycache__"))
        subprocess.run(["git", "apply", str(ROOT / f"v{number}.patch")], cwd=tmp, check=True)
        require(v.package_hash(folder) == CANDIDATES[number], "Unexpected reconstruction")
        require(v.audit.card_routes(folder) == v.audit.card_routes(active), "Changed order")
        yield {"x" + number: active, "f" + number: folder}


def compare(draft, branch, project, version, skill):
    """Both branches continue the SAME first run, never a new Plan."""
    tag = project + "-" + version
    code = v.package_hash(skill)
    number = version[1:]
    require(branch["run"] == tag and branch["project"] == project and branch["phase"] == "review",
            f"{tag}: unexpected assignment")
    require(draft["run"] == project + "-f" + number + "-draft", f"{tag}: wrong source")
    # validate_pair also checks the session, exact text, number of previous tools and timestamps.
    # Use a naming alias for this one assertion, not a second draft in the data or cost.
    v.validate_pair({**draft, "run": tag + "-draft"}, branch)
    metrics = v.validate_trace(branch, v.exam(project), v.PROJECTS[project], code, v.package_hash(v.SKILL))
    body = (skill / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
    for step in branch["steps"]:
        for tool in step["tools"]:
            if tool["ok"] and tool["tool"] == "skill":
                require(v.audit.digest(body) == tool["body_sha256"], f"{tag}: skill body")
            if tool["ok"] and tool.get("sha256"):
                key = tool["path"].removeprefix("@skill/")
                require(v.file_hash(skill / key) == tool["sha256"], f"{tag}: card hash")
    original = ROOT / project / f"f{number}-draft.md"
    revised = ROOT / project / (version + ".md")
    snapshots = v.changes.replay(original.read_bytes().decode("utf-8"),
                                 v.load(ROOT / "changes" / (tag + ".json")), branch["snapshots"])
    require(snapshots[-1].encode("utf-8") == revised.read_bytes(), f"{tag}: saved file")
    require(branch["chat_matches"] == (branch["answer_sha256"] == branch["saved_sha256"]),
            f"{tag}: chat comparison")
    displayed = revised if branch["chat_matches"] else ROOT / project / (version + "-chat.md")
    require(v.file_hash(displayed) == branch["answer_sha256"], f"{tag}: chat digest")
    return metrics


def compare_controls(project, draft, a, b, number):
    """Diagnostic, not part of promote(): evaluate all control plans anew."""
    installed = v.package_hash(v.SKILL)
    controls = [v.inspect_run(v.ROOT / project / (tag + ".json"), installed, installed)
                for tag in ("d01", "b02", "b03")]
    primary = [*controls, draft]
    require(len({t["session_sha256"] for t in primary}) == len(primary), "Repeated initial session")
    for item in controls:
        require(item["phase"] == "control" and not item["observed_striker"], "Not an unexposed control")
        for field in ("prompt", "model", "opencode", "agent", "temperature", "revision", "user_sha256",
                      "max_tokens", "model_evidence", "tools"):
            require(item[field] == draft[field], f"{project}: initial {field} differed")
        require(v.check_calendar(item) == v.check_calendar(draft), "Initial system message changed")
        require(v.datetime.fromisoformat(item["start_utc"]).timestamp() + item["elapsed_s"]
                < v.datetime.fromisoformat(draft["start_utc"]).timestamp(), "Control received later")
    records = {r["run"]: r for r in (*primary, a, b)}
    source = v.load(ROOT / "ratings" / (project + f"-controls{number}.json"))
    grades = v.validate_ratings(source, list(records), records)
    arms = [controls, [draft], [a], [b]]
    print(project, "separate comparison with all three plain controls:")
    for label, criteria in (("total /20", slice(None)), ("criteria 3–8 /12", slice(2, 8))):
        c, d, x, y = [v.mean(sum(row[criteria]) for r in arm for row in grades[r["run"]]) for arm in arms]
        print(f"{label}: C={c:.3f} D={d:.3f} A={x:.3f} B={y:.3f}; "
              f"B−C={y-c:+.3f}, B−D={y-d:+.3f}, B−A={y-x:+.3f}")
    cost = v.mean(v.usage(r) for r in controls)
    print(f"C tokens/plan {cost:.1f}, (D+A)/C={(v.usage(draft)+v.usage(a))/cost:.3f}x, "
          f"(D+B)/C={(v.usage(draft)+v.usage(b))/cost:.3f}x")


def panel(project, skills):
    installed = v.package_hash(v.SKILL)
    folder = ROOT / project
    number = next(iter(skills))[1:]
    require(list(skills) == ["x" + number, "f" + number], "Arms or order")
    d = v.inspect_run(folder / f"f{number}-draft.json", installed, installed)
    a, b = (v.load(folder / (name + ".json")) for name in skills)
    if number == "14":
        for meta in (d, a, b):
            require(meta["focus"] == {"client_ms": 1200000, "registered": REGISTRATION},
                    "Wrong conditions")
    require(v.hash_ok(a["source_profile_sha256"]), "Missing source profile digest")
    for field in ("prompt", "model", "temperature", "revision", "initial_messages", "prior_tool_calls",
                  "draft_sha256", "source_profile_sha256", "session_sha256", "user_sha256", "tools"):
        require(a[field] == b[field], f"{project}: different {field}")
    first, other = (a, b) if project == "jsb" else (b, a)
    require(v.datetime.fromisoformat(first["start_utc"]).timestamp() + first["elapsed_s"]
            <= v.datetime.fromisoformat(other["start_utc"]).timestamp() + .002, "Unexpected review order")
    for r in (a, b):
        require(r["system_sha256"][0] in v.REVIEW_CLOCK, "Unknown review system message")
        v.check_calendar(r)
    records = {r["run"]: r for r in (d, a, b)}
    names = list(records)
    grades = v.validate_ratings(v.load(ROOT / "ratings" / (project + f"-duel{number}.json")), names, records)
    for version, revision in zip(skills, (a, b)):
        metrics = compare(d, revision, project, version, skills[version])
        print(v.profile(revision["run"], revision), "cards / turns", metrics["cards"], "/",
              metrics["card_turns"], "read draft", metrics["read_original"], "changes", metrics["changes"],
              "read final", metrics["read_updated"], "exact chat", revision["chat_matches"])
    # By the registered gate, assess order on candidate B (the second member).
    ordered = all(metrics[k] for k in ("active_first", "ordered", "isolated", "saved_first", "read_original"))
    totals = [sum(map(sum, grades[n])) for n in names]
    core = [sum(sum(row[2:8]) for row in grades[n]) for n in names]
    print(project, f"D, v11, v{number}:", [round(n / 3, 3) for n in totals],
          "criteria 3–8:", [round(n / 3, 3) for n in core])
    tokens = [v.usage(r) for r in records.values()]
    print("Tokens D, D+A, D+B:", tokens[0], tokens[0] + tokens[1], tokens[0] + tokens[2],
          "actual", sum(tokens))
    compare_controls(project, d, a, b, number)
    return {"totals": totals, "core": core, "ordered": ordered}


def promote(results):
    """Each point of the mean corresponds to six unrounded reviewer points."""
    if set(results) != {"jsb", "owui"}:
        return False
    rows = list(results.values())
    if not all(row["ordered"] and row["totals"][2] >= row["totals"][0] for row in rows):
        return False
    d, a, b = map(sum, zip(*(r["totals"] for r in rows)))
    kd, ka, kb = map(sum, zip(*(r["core"] for r in rows)))
    return b >= a + 3 and b >= d + 6 and kb > max(kd, ka)


if __name__ == "__main__":
    for number in CANDIDATES:
        with packages(number) as versions:
            results = {p: panel(p, versions) for p in ("jsb", "owui")}
        print("v" + number, "eligible for a new independent test:", promote(results))
