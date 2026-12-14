"""Offline accounting fixtures, not model measurements."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import usage


class Accounting(unittest.TestCase):
    def test_cache_is_included_in_input(self):
        row = {"requests": 2, "steps": [{"input": 100, "output": 7, "cached": 90}],
               "http_errors": [503], "calls_with_unknown_usage": 1}
        result = usage.count(row, "trial")
        self.assertEqual((result["total"], result["cached"], result["unknown"]), (107, 90, 1))
        row["http_errors"] = []
        with self.assertRaises(ValueError):
            usage.count(row, "trial")

    def test_interruption_does_not_erase_a_completed_call(self):
        row = {"requests": 2, "completed_calls": 1, "unknown_usage": 1,
               "input": 70, "cached": 70, "output": 5}
        result = usage.count(row, "trial")
        self.assertEqual((result["total"], result["known"], result["unknown"]), (75, 1, 1))
        for field, n in (("completed_calls", 2), ("cached", 71), ("output", -1)):
            with self.assertRaises(ValueError):
                usage.count({**row, field: n}, "trial")

    def test_exclude_ratings_reject_duplicate_phases(self):
        with tempfile.TemporaryDirectory() as parent, patch.object(usage, "ROOT", Path(parent)):
            base = Path(parent) / "draft-first"
            base.mkdir()
            data = json.dumps({"run": "rg-f01", "model": usage.MODEL,
                               "requests": 1, "steps": [{"input": 100, "output": 1, "cached": 0}]})
            (base / "one.json").write_text(data, encoding="utf-8")
            (base / "ratings.json").write_text('[{"run":"rg-f01"}]', encoding="utf-8")
            self.assertEqual(len(list(usage.receipts())), 1)
            (base / "duplicate.json").write_text(data, encoding="utf-8")
            with self.assertRaises(ValueError):
                list(usage.receipts())

    def test_do_not_pool_experiments(self):
        labels = {usage.group(shelf, run) for shelf, run in (
            ("architecture", "jsb-b01"), ("draft-first", "jsb-x01-draft"),
            ("draft-first", "rg-f01"), ("draft-first", "rg-n01"), ("draft-first", "rg-f04"),
            ("draft-first", "rg-n04"), ("focus", "jsb-x16"), ("transfer", "pytest-f01"),
        )}
        self.assertEqual(len(labels), 8)


if __name__ == "__main__":
    unittest.main()
