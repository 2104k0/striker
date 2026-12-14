"""Regression tests for the two actual gaps; not quality measurements."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps as g


class InterruptedTransfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = g.audit()

    def test_five_real_texts_and_one_empty_slot_per_project(self):
        self.assertFalse(g.t.approved(self.results))
        for data in self.results.values():
            self.assertEqual(len(data["g"]), 5)
            self.assertEqual(list(map(len, data["g"])), [6]*5)
            self.assertNotIn(data["stopped"]["run"], [r["run"] for r in data["entries"]])
        self.assertTrue(self.results["pillow"]["first"])
        self.assertFalse(self.results["pytest"]["first"])

    def test_partial_file_cannot_be_an_extra_primary_score(self):
        p = "pytest"
        recs = {r["run"]: r for r in self.results[p]["entries"]}
        omitted = {"pytest-f02": "pytest-f02"}
        rows = g.v.load(g.ROOT / "ratings" / "pytest-transfer.json")
        gap = next(x for x in rows[0] if "omitted" in x)
        gap["grades"] = [0]*10
        with self.assertRaises(ValueError):
            g.v.validate_ratings(rows, list(recs), recs, omitted)

    def test_readback_misses_35_lines(self):
        rec = self.results["pytest"]["stopped"]
        spans = [tool["ranges"]["after"] for step in rec["steps"]
                 for tool in step["tools"] if "ranges" in tool]
        self.assertFalse(g.v.audit.complete(spans))
        self.assertTrue(g.v.audit.complete([[1, 35, 374], *spans]))

    def test_different_draft_fails_even_without_stop(self):
        with tempfile.TemporaryDirectory() as work:
            package = g.t.reconstruct(work)
            for p, data in self.results.items():
                c, d = deepcopy(data["entries"][-2:])
                d["answer_sha256"] = "0" * 64
                with self.assertRaises(ValueError):
                    g.interrupted(p, c, d, package)


if __name__ == "__main__":
    unittest.main()
