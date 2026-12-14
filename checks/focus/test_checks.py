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

    def test_patch_and_route(self):
        for number in checks.CANDIDATES:
            with checks.packages(number) as versions:
                routes = [checks.v.audit.card_routes(p) for p in versions.values()]
                self.assertEqual(len(routes[0]), 14)
                self.assertEqual(routes[0], routes[1])


if __name__ == "__main__":
    unittest.main()
