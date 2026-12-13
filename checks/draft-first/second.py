#!/usr/bin/env python3
"""Check the supplementary panel: identical drafts, ordinary rereview vs Striker."""

from datetime import datetime
from statistics import mean

from changes import replay
import verify as v


ROOT = v.ROOT / "second"
NATURAL = v.REVIEW.removeprefix("Вызови навык striker. ").replace(" карточками", "")
require = v.require


def check_fork(d, n, r):
    """Check primary side normally; N must be the same continuation minus the skill."""
    v.validate_pair(d, r)
    name = n["run"]
    require(name == r["run"].replace("-f", "-n") and n["phase"] == "review",
            f"{name}: wrong regular review")
    require(v.hash_ok(r["source_profile_sha256"]), f"{name}: invalid profile digest")
    same = ("project", "revision", "model", "model_evidence", "opencode", "agent", "temperature",
            "max_tokens", "tools", "session_sha256", "draft_sha256", "source_profile_sha256",
            "initial_messages", "prior_tool_calls")
    for field in same:
        require(n[field] == r[field], f"{name}: different {field}")
    require(len(n["user_sha256"]) == 2 and n["user_sha256"][:1] == r["user_sha256"][:1]
            and n["user_sha256"][1] != r["user_sha256"][1] and n["prompt"] == NATURAL,
            f"{name}: changed prompt history")
    require(datetime.fromisoformat(d["start_utc"]).timestamp() + d["elapsed_s"]
            <= datetime.fromisoformat(n["start_utc"]).timestamp() + .002, f"{name}: overlapping review")
    v.audit.catalog(n["catalog"], False)
    v.ordinary_visibility(n, d)
    v.check_calendar(n)
    v.check_timeout(n)
    steps = n["steps"]
    require(steps and n["requests"] == len(steps) + len(n["http_errors"]), f"{name}: request count")
    for i, step in enumerate(steps, 1):
        require(step["n"] == i and step["end"] == ("stop" if i == len(steps) else "tool-calls")
                and (i < len(steps) or not step["tools"]), f"{name}: step order")
        require(all(type(step[k]) is int and step[k] >= 0 for k in ("input", "output", "cached"))
                and step["cached"] <= step["input"], f"{name}: usage")
        for t in step["tools"]:
            path = t.get("path", "")
            require(t["tool"] in n["tools"] and t["tool"] != "skill" and "@skill/" not in path,
                    f"{name}: unexpected tool")
            if t["tool"] in v.audit.WRITE and t["ok"]:
                require(path == v.WORK, f"{name}: off-target edit")
    snapshots = n["snapshots"]
    require(snapshots and snapshots[0]["n"] == 0 and snapshots[0]["cause"] == "plan"
            and snapshots[0]["sha256"] == n["draft_sha256"]
            and snapshots[-1]["sha256"] == n["saved_sha256"], f"{name}: file evidence")
    require(all(a["n"] <= b["n"] <= len(steps) and a["sha256"] != b["sha256"]
                for a, b in zip(snapshots, snapshots[1:])), f"{name}: snapshot order")


def check_file(folder, stem, draft, n):
    path = folder / (stem + ".md")
    snapshots = replay(draft.read_bytes().decode("utf-8"),
                       v.load(ROOT / "changes" / (n["run"] + ".json")), n["snapshots"])
    require(snapshots[-1].encode("utf-8") == path.read_bytes(), "Missing N file or wrong contents")
    require(n["chat_matches"] == (n["saved_sha256"] == n["answer_sha256"]), "Chat comparison")
    chat = path if n["chat_matches"] else folder / (stem + "-chat.md")
    require(v.file_hash(chat) == n["answer_sha256"], "Wrong chat")


def panel(project, phase=None):
    if phase is None:
        phase = "again" if project == "httpx" else "second"
    require(phase in v.SUPPLEMENT, "Expected supplementary panel")
    frozen = v.load(v.ROOT / "freeze.json")["package_sha256"]
    require(v.package_hash(v.SKILL) == frozen, "Unrecognized package")
    records, triples = {}, []
    groups = v.conditions(project, phase)
    for plain_id, draft_id, review_id in zip(*groups, strict=True):
        stem, plain = review_id.split("-")[1], plain_id.split("-")[1]
        require(draft_id == review_id + "-draft", "Mismatched first-stage identifiers")
        folder = v.ROOT / project
        d, r = (v.inspect_run(folder / (tag + ".json"), frozen, frozen)
                for tag in (stem + "-draft", stem))
        n = v.load(ROOT / project / (plain + ".json"))
        check_fork(d, n, r)
        check_file(ROOT / project, plain, folder / (stem + "-draft.md"), n)
        print(v.profile(n["run"], n), "file changes", len(n["snapshots"]) - 1,
              "exact chat", n["chat_matches"])
        triple = [item["run"] for item in (d, n, r)]
        triples.append(triple)
        records.update(zip(triple, (d, n, r)))
    require(triples and len({records[t[0]]["session_sha256"] for t in triples}) == len(triples),
            "Missing comparisons or repeated chat")
    grades = v.validate_ratings(v.load(ROOT / "ratings" / (project + "-" + phase + ".json")),
                                sum(triples, []), records, v.omissions(project, phase))
    for names in triples:
        yield ([mean(map(sum, grades[k])) for k in names], [v.usage(records[k]) for k in names])


def report(label, values):
    d, n, r = (mean(col) for col in zip(*(scores for scores, _ in values)))
    a, b, c = (sum(col) for col in zip(*(tokens for _, tokens in values)))
    print(f"{label} D {d:.3f}, N {n:.3f}, R {r:.3f}; N-D {n-d:+.3f}, R-D {r-d:+.3f}, "
          f"R-N {r-n:+.3f}; tokens D+N={a+b}, D+R={a+c}; actual D+N+R={a+b+c}")


if __name__ == "__main__":
    for repo, phase in (("rg", "second"), ("httpx", "again"), ("rg", "again")):
        title = repo + "-" + phase
        if not (ROOT / "ratings" / (title + ".json")).is_file():
            print(title, "not available")
            continue
        rows = list(panel(repo, phase))
        clean = []
        for name, row in zip(v.conditions(repo, phase)[1], rows, strict=True):
            tag = name.split("-", 1)[1]
            report(name, [row])
            if not v.load(v.ROOT / repo / (tag + ".json"))["observed_striker"]:
                clean.append(row)
        report(title, rows)
        if clean and clean != rows:
            report(title + " excluding path disclosures", clean)
