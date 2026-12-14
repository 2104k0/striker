"""Only validator boundary tests. These fixtures are never used as experimental results."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks as t


class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p, cls.q = t.PROJECTS

    def setUp(self):
        self.rows = {
            self.p: {"strict": True, "totals": [119, 125, 130], "core": [67, 70, 71]},
            self.q: {"strict": True, "totals": [121, 136, 134], "core": [73, 71, 71]},
        }

    def test_exact_ten_percent(self):
        self.assertTrue(t.approved(self.rows))
        self.rows[self.q]["totals"][2] -= 1
        self.assertFalse(t.approved(self.rows))

    def test_not_just_gain_over_an_independent_control(self):
        self.rows[self.p]["totals"][1] += 3
        self.assertFalse(t.approved(self.rows))

    def test_no_regression_on_one_project(self):
        self.rows[self.p]["totals"][2] = 118
        self.rows[self.q]["totals"][2] = 151
        self.assertFalse(t.approved(self.rows))

    def test_core_required_against_both_references(self):
        self.rows[self.p]["core"][1] += 1
        self.assertFalse(t.approved(self.rows))
        self.rows[self.p]["core"] = [69, 70, 71]
        self.assertFalse(t.approved(self.rows))

    def test_missing_or_nonstrict_sample(self):
        self.rows[self.p]["strict"] = False
        self.assertFalse(t.approved(self.rows))
        self.rows[self.p] = None
        self.assertFalse(t.approved(self.rows))
        self.rows.pop(self.p)
        self.assertFalse(t.approved(self.rows))

    def test_reporting_uses_paired_raters(self):
        import report
        self.assertEqual(report.signs([[2], [0], [1]], [[0], [2], [1]]), "1/1/1")
        self.assertEqual(report.gain(132, 120), "+10.0%")
        self.assertEqual(report.gain(11, 0), "—")
        self.assertEqual(report.score([[0, 1, 2], [2, 2, 0]], slice(1, 3)), 2.5)

    def test_rebuild_and_registered_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            t.reconstruct(tmp)
        for p in self.rows:
            self.assertTrue(t.question(p))

    @staticmethod
    def fixture():
        # Original CLI traces from an older rollout on JSBSim, plus wrapper-only
        # metadata for this unit test. Not a transfer project or an observed triplet.
        c, d, r = [t.v.load(t.v.ROOT / "jsb" / (name + ".json")) for name in ("d01", "x01-draft", "x01")]
        m = t.v.validate_trace(r, t.v.exam("jsb"), t.v.PROJECTS["jsb"], r["package_sha256"],
                               t.v.package_hash(t.v.SKILL))
        for letter, row in zip(("b01", "f01-draft", "f01"), (c, d, r)):
            row["run"] = "jsb-" + letter
            row["comparison"] = {"group": "jsb-f01", "launcher_revision": t.LAUNCHER,
                                 "registration": t.REGISTRATION, "request_timeout_ms": 1200000}
        return c, d, r, m

    def test_invocation_checks(self):
        c, d, r, m = self.fixture()
        self.assertTrue(t.validate_invocation(c, d, r, m))
        for row, key, value in (
            (c, "session_sha256", d["session_sha256"]),
            (c, "prompt", "another question"),
            (d, "comparison", {**c["comparison"], "request_timeout_ms": 420000}),
            (d, "start_utc", c["start_utc"]),
            (r, "user_sha256", c["user_sha256"] * 2),
            (r, "draft_sha256", "0" * 64),
        ):
            old = row[key]
            row[key] = value
            with self.assertRaises(ValueError):
                t.validate_invocation(c, d, r, m)
            row[key] = old

    def test_cli_and_order_are_independent_from_grades(self):
        c, d, r, m = self.fixture()
        self.assertFalse(t.validate_invocation(c, d, {**r, "stdout_matches": False}, m))
        self.assertFalse(t.validate_invocation(c, d, {**r, "launcher_rc": 1}, m))
        for key in ("read_updated", "read_original", "ordered", "isolated", "active_first", "changes"):
            self.assertFalse(t.validate_invocation(c, d, r, {**m, key: False}))
        # CLI prints the saved file; an inexact chat gets a separate diagnostic.
        self.assertTrue(t.validate_invocation(c, d, {**r, "chat_matches": False}, m))


if __name__ == "__main__":
    unittest.main()
