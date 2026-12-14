"""Boundary checks for the same-draft trial. No provider calls."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks


class TestGate(unittest.TestCase):
    def setUp(self):
        self.rows = {
            "jsb": {"totals": [30, 32, 34], "core": [16, 17, 18], "ordered": True},
            "owui": {"totals": [30, 31, 32], "core": [17, 17, 17], "ordered": True},
        }

    def test_exact_threshold(self):
        self.assertTrue(checks.promote(self.rows))

    def test_no_rounding(self):
        self.rows["jsb"]["totals"][1] += 1
        self.assertFalse(checks.promote(self.rows))

    def test_draft_gain_required(self):
        self.rows["owui"]["totals"][0] += 1
        self.assertFalse(checks.promote(self.rows))

    def test_no_project_may_degrade(self):
        self.rows["jsb"]["totals"][2] += 5
        self.rows["owui"]["totals"][2] -= 3
        self.assertFalse(checks.promote(self.rows))

    def test_core_must_increase(self):
        self.rows["jsb"]["core"][2] -= 1
        self.assertFalse(checks.promote(self.rows))

    def test_order_and_coverage(self):
        self.rows["owui"]["ordered"] = False
        self.assertFalse(checks.promote(self.rows))
        self.rows.pop("owui")
        self.assertFalse(checks.promote(self.rows))

    def test_registration_matches_every_arm(self):
        def settings(number):
            return {"focus": {"client_ms": 1200000, "registered": checks.REGISTRATIONS[number]}}
        checks.validate_settings("13", [{}, {}, {}])
        for number, other in (("14", "15"), ("15", "14"), ("16", "15")):
            good = settings(number)
            checks.validate_settings(number, [good, good, good])
            for bad in ({}, settings(other), {"focus": {**good["focus"], "client_ms": 420000}}):
                with self.assertRaises(ValueError):
                    checks.validate_settings(number, [good, bad, good])

    def test_interrupted_attempts_are_ineligible(self):
        with checks.packages("15") as skills:
            for project in ("jsb", "owui"):
                draft = checks.v.load(checks.ROOT / project / "f15-draft.json")
                stop = checks.interrupted(project, draft, skills)
                self.assertEqual(stop["unknown_usage"], 1)
                other = checks.interrupted(project, draft, skills, second=True)
                self.assertNotEqual(other["run"], stop["run"])
                self.assertEqual(other["draft_sha256"], stop["draft_sha256"])
                self.assertEqual(other["transport_error"], "RemoteProtocolError")
                with self.assertRaises(ValueError):
                    checks.interrupted(project, {**draft, "answer_sha256": "0" * 64}, skills)
                self.assertFalse(checks.promote({**self.rows, project: None}))

    def test_patch_and_route(self):
        for number in checks.CANDIDATES:
            with checks.packages(number) as versions:
                routes = [checks.v.audit.card_routes(p) for p in versions.values()]
                self.assertEqual(len(routes[0]), 14)
                self.assertEqual(routes[0], routes[1])


if __name__ == "__main__":
    unittest.main()
