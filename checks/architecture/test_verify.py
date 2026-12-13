"""Regression checks for the experiment audit. Mutations use temporary copies."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import shutil
import tempfile
import unittest

import check_session
import verify


class AuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "jsb"
        self.folder.mkdir()
        for name in ("b01.md", "b01.json", "question.md"):
            shutil.copyfile(verify.ROOT / "jsb" / name, self.folder / name)
        self.trace = self.folder / "b01.json"
        self.run = verify.load(self.trace)
        self.latest = verify.package_hash(verify.SKILL)

    def inspect(self):
        self.trace.write_text(json.dumps(self.run), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            return verify.inspect(self.trace, self.latest, [])

    def test_control_is_valid(self):
        self.assertEqual(self.inspect()["run"], "jsb-b01")

    def test_prompt_edit(self):
        self.run["prompt"] += " Extra hints."
        with self.assertRaisesRegex(ValueError, "prompt drift"):
            self.inspect()

    def test_contaminated_control(self):
        self.run["catalog"].append("striker")
        with self.assertRaisesRegex(ValueError, "skill catalog"):
            self.inspect()

    def test_skill_read_in_control(self):
        self.run["steps"][0]["tools"].append(
            {"tool": "read", "path": "@skill/references/final-review.md", "ok": False}
        )
        with self.assertRaisesRegex(ValueError, "baseline attempted"):
            self.inspect()

    def test_answer_edit(self):
        self.trace.with_suffix(".md").write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "answer changed"):
            self.inspect()

    def test_impossible_cache_count(self):
        step = self.run["steps"][0]
        step["cached"] = step["input"] + 1
        with self.assertRaisesRegex(ValueError, "usage"):
            self.inspect()

    def test_inconsistent_token_totals(self):
        audit = verify.load(verify.ROOT / "request-audit.json")
        audit["runs"] = {"jsb-b01": audit["runs"]["jsb-b01"]}
        audit["runs"]["jsb-b01"]["input"] += 1
        path = self.root / "transport.json"
        path.write_text(json.dumps(audit), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "input totals"):
            verify.audit_transport(path, {"jsb-b01": self.run})

    def stopped(self, change):
        name = "owui-v2-reads.json"
        r = verify.load(verify.ROOT / name)
        user_hash = r["user_message_sha256"]
        change(r)
        path = self.root / name
        path.write_text(json.dumps(r), encoding="utf-8")
        with redirect_stdout(io.StringIO()):
            return verify.stopped_attempt(path, set(), user_hash)

    def test_repeat_receipt(self):
        self.assertEqual(self.stopped(lambda r: None), "owui-v2")

    def test_early_interruption(self):
        with self.assertRaisesRegex(ValueError, "stop threshold"):
            self.stopped(lambda r: r.update(identical_streak=99, no_new_line_streak=199))

    def test_changed_coverage(self):
        def mutate(r):
            r["ranges_first_last_new"][-1][2] = 1

        with self.assertRaisesRegex(ValueError, "wrong new-line count"):
            self.stopped(mutate)

    def test_no_out_of_range_grade(self):
        path = self.root / "scores.json"
        path.write_text(json.dumps({"jsb-b01": [[3] * 10] * 4}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "scores"):
            verify.scores(path, {"jsb-b01": self.run})


class SelectionTests(unittest.TestCase):
    def choose(self, differences, batch=False):
        records, pilots = {}, {}
        for project, delta in zip(("jsb", "owui"), differences):
            name = project + "-v9"
            records[name] = {"steps": [{"n": 1 if batch else n,
                                         "tools": [{"ok": True, "sha256": "fixture"}]}
                                        for n in range(1, 15)]}
            a = {"run": project + "-b01", "grades": [1] * 10}
            b = {"run": name, "grades": [1 + (1 if delta >= 0 else -1)] * abs(delta)
                 + [1] * (10 - abs(delta))}
            pilots[project + "-prototype9"] = [[a, b], [b, a]]
        return verify.selection(records, pilots)

    def test_limit_is_inclusive(self):
        self.assertEqual(self.choose((3, -2)), "v9")

    def test_no_net_gain(self):
        self.assertEqual(self.choose((2, -2)), "v8")

    def test_larger_local_regression(self):
        self.assertEqual(self.choose((5, -3)), "v8")

    def test_batched_candidate(self):
        self.assertEqual(self.choose((1, 2), batch=True), "v8")


class PrivateSessionTests(unittest.TestCase):
    """Small artificial event fragments test the parser, not model behaviour."""

    def setUp(self):
        self.catalog = ["customize-opencode", "striker"]
        self.routes = check_session.runpy.run_path(str(verify.SKILL / "scripts/review.py"))["routes"](verify.SKILL)
        self.files = self.routes["repository"] + self.routes["final"]
        body = (verify.SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
        self.activate = self.tool("skill", {"name": "striker"}, body)
        self.project = self.tool("grep", {"pattern": "entry", "path": "/repo"}, "1: entry")
        self.reads = []
        for f in self.files:
            lines = (verify.SKILL / "references" / f).read_text(encoding="utf-8").splitlines()
            shown = "<content>\n" + "\n".join(f"{i}: {s}" for i, s in enumerate(lines, 1)) + "\n</content>"
            self.reads.append(self.tool("read", {"filePath": "C:\\skills\\striker\\references\\" + f}, shown))

    @staticmethod
    def tool(name, args, output):
        return {"tool": name, "state": {"status": "completed", "input": args, "output": output}}

    @staticmethod
    def events(turns):
        def event(kind, **part):
            return json.dumps({"sessionID": "fixture", "type": kind, "part": part})
        for turn in turns:
            yield event("step_start")
            for tool in turn:
                yield event("tool_use", **tool)
            yield event("step_finish", reason="tool-calls")
        yield event("step_start")
        yield event("text", text="Final.")
        yield event("step_finish", reason="stop")

    def turns(self):
        result = [[self.activate]]
        for i, read in enumerate(self.reads):
            if i:
                result.append([self.project])
            result.append([read])
        return result

    def audit(self, turns, strict=False):
        return check_session.audit(self.catalog, self.events(turns), "repository", require_project_turns=strict)

    def test_interleaved(self):
        result = self.audit(self.turns(), strict=True)
        self.assertEqual(result["intervals_with_project_tools"], len(self.files) - 1)

    def test_baseline(self):
        result = check_session.audit(self.catalog[:1], self.events([[self.project]]), "baseline")
        self.assertEqual((result["cards"], result["project_tools"]), (0, 1))

    def test_extra_global_skill(self):
        with self.assertRaisesRegex(ValueError, "Unexpected skill catalog"):
            check_session.audit(self.catalog, self.events([[self.project]]), "baseline")

    def test_read_only_file_names(self):
        self.activate["state"]["output"] = "striker\n" + "\n".join(self.files)
        with self.assertRaisesRegex(ValueError, "incomplete SKILL.md"):
            self.audit(self.turns())

    def test_partial_card(self):
        self.reads[0]["state"]["output"] = "<content>\n1: heading\n</content>"
        with self.assertRaisesRegex(ValueError, "partial card"):
            self.audit(self.turns())

    def test_batched(self):
        with self.assertRaisesRegex(ValueError, "batched"):
            self.audit([[self.activate], self.reads])

    def test_after_activation(self):
        with self.assertRaisesRegex(ValueError, "before activation"):
            self.audit([[self.activate, self.reads[0]]] + [[r] for r in self.reads[1:]])

    def test_cards_without_project_checks(self):
        turns = [[self.activate]] + [[r] for r in self.reads]
        self.assertEqual(self.audit(turns)["intervals_with_project_tools"], 0)
        with self.assertRaisesRegex(ValueError, "Separate project checks"):
            self.audit(turns, strict=True)

    def test_mixed_turn(self):
        turns = self.turns()
        turns[-1].append(self.project)
        with self.assertRaisesRegex(ValueError, "mixed"):
            self.audit(turns)


if __name__ == "__main__":
    unittest.main()
