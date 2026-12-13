"""Corrupt copies of public data locally; never send trial data to a service."""

from copy import deepcopy
import unittest

import verify


class TraceChecks(unittest.TestCase):
    def setUp(self):
        self.data = verify.load(verify.ROOT / "jsb" / "d01.json")

    def check(self, data):
        return verify.validate_trace(data, verify.exam("jsb"), verify.PROJECTS["jsb"], None, None)

    def test_control(self):
        self.assertIsNone(self.check(self.data))

    def test_extra_profile_or_prompt(self):
        for changes in ({"prompt": "Extra hints"}, {"catalog": ["customize-opencode", "striker"]},
                        {"observed_striker": True}, {"user_sha256": ["d" * 64] * 2},
                        {"agent": "review"}, {"prior_tool_calls": 1}, {"initial_messages": 3},
                        {"model_evidence": ["another model"]}, {"requests": 123}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    self.check(self.data | changes)

    def test_usage(self):
        self.data["steps"][0]["cached"] = self.data["steps"][0]["input"] + 1
        with self.assertRaises(ValueError):
            self.check(self.data)

    def test_accidental_skill_access(self):
        self.data["steps"][0]["tools"].append({"ok": True, "tool": "read",
                                                "path": "@skill/references/final-review.md"})
        with self.assertRaises(ValueError):
            self.check(self.data)


class PresentationChecks(unittest.TestCase):
    def setUp(self):
        # Fictional reviewer rows verify the combinatorics; these are not benchmark data.
        self.names = list("abcdef")
        self.records = {x: {"answer_sha256": verify.audit.digest(x)} for x in self.names}
        self.rows = []
        for i in range(6):
            row = []
            for j in (0, 1, 5, 2, 4, 3):
                x = self.names[(j + i) % 6]
                row.append({"run": x, "sha256": verify.audit.digest(x), "grades": [1] * 10})
            self.rows.append(row)

    def check(self, rows):
        return verify.validate_ratings(rows, self.names, self.records)

    def test_balanced(self):
        self.assertEqual(len(self.check(self.rows)), 6)

    def test_missing_draft_preserves_six_slots_without_grades(self):
        rows = deepcopy(self.rows)
        names = self.names[:4]
        omitted = {"e": "e", "f": "e"}
        records = {k: self.records[k] for k in names}
        for row in rows:
            for i, item in enumerate(row):
                if item["run"] in omitted:
                    row[i] = {"run": item["run"], "omitted": "e"}
        grades = verify.validate_ratings(rows, names, records, omitted)
        self.assertEqual(list(grades), names)
        self.assertTrue(all(len(g) == 6 for g in grades.values()))
        with self.assertRaisesRegex(ValueError, "Existing text"):
            verify.validate_ratings(rows, names, self.records, omitted)
        next(item for item in rows[0] if "omitted" in item)["grades"] = [0] * 10
        with self.assertRaisesRegex(ValueError, "invalid empty"):
            verify.validate_ratings(rows, names, records, omitted)

    def test_wrong_text_or_grade(self):
        for changes in ({"sha256": verify.audit.digest("other")}, {"grades": [1] * 9},
                        {"grades": [0] * 9 + [3]}, {"grades": [True] * 10}):
            rows = deepcopy(self.rows)
            rows[0][3].update(changes)
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_order_and_coverage(self):
        for rows in (self.rows[:-1], self.rows[1:] + self.rows[-1:],
                     [sorted(row, key=lambda x: x["run"]) for row in self.rows]):
            with self.assertRaises(ValueError):
                self.check(rows)

    def test_balanced_columns_do_not_imply_balanced_neighbours(self):
        seq = sorted(self.rows[0], key=lambda x: x["run"])
        rows = [seq[i:] + seq[:i] for i in range(6)]
        with self.assertRaisesRegex(ValueError, "neighbours"):
            self.check(rows)



class PairChecks(unittest.TestCase):
    def setUp(self):
        self.before = verify.load(verify.ROOT / "jsb" / "v10-draft.json")
        self.after = verify.load(verify.ROOT / "jsb" / "v10.json")

    def check_review(self, after):
        return verify.validate_trace(after, verify.exam("jsb"), verify.PROJECTS["jsb"],
                                     verify.PILOTS["v10"], verify.package_hash(verify.SKILL))

    def test_pair_identity(self):
        verify.validate_pair(self.before, self.after)
        for changes in ({"run": "jsb-v99"}, {"phase": "draft"}, {"session_sha256": "c" * 64},
                        {"draft_sha256": "d" * 64}, {"revision": "a" * 40}, {"prior_tool_calls": 0},
                        {"start_utc": self.before["start_utc"]}):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    verify.validate_pair(self.before, self.after | changes)

    def test_snapshots_and_activation(self):
        self.check_review(self.after)
        for changes in ({"saved_sha256": "a" * 64}, {"snapshots": self.after["snapshots"][1:]},
                        {"skill_calls": ["another-skill"]}, {"package_sha256": "f" * 64},
                        {"skill_in_messages": 0}):
            with self.subTest(keys=changes.keys()):
                with self.assertRaises(ValueError):
                    self.check_review(self.after | changes)

    def test_edit_before_first_card_is_flagged_even_if_file_unchanged(self):
        data = deepcopy(self.after)
        data["steps"][0]["tools"].append({"tool": "edit", "ok": True, "path": verify.WORK})
        self.assertFalse(self.check_review(data)["saved_first"])

    def test_wrong_edit_target(self):
        data = deepcopy(self.after)
        data["steps"][0]["tools"].append({"tool": "edit", "ok": True, "path": "src/other"})
        with self.assertRaisesRegex(ValueError, "off-target"):
            self.check_review(data)


class PilotChoiceChecks(unittest.TestCase):
    def setUp(self):
        def row(r):
            return {"C": 34, "D": 35, "R": r, "core": 22, "route": True}

        self.results = {"jsb-v10": row(55), "jsb-v11": row(43), "owui-v11": row(42),
                        "jsb-v12": row(40), "owui-v12": row(48)}

    def test_exact_improvement_and_loss_boundaries(self):
        self.assertEqual(verify.choose_pilot(self.results), "v12")

    def test_insufficient_improvement(self):
        self.results["owui-v12"]["R"] -= 1
        self.assertEqual(verify.choose_pilot(self.results), "v11")

    def test_large_drop_or_domain_regression_or_broken_route(self):
        for changes in ({"R": 39}, {"core": 21}, {"route": False}):
            data = deepcopy(self.results)
            data["owui-v12"]["R"] = 60
            data["jsb-v12"].update(changes)
            self.assertEqual(verify.choose_pilot(data), "v11")

    def test_no_candidate_on_failed_gates(self):
        self.results["jsb-v11"]["D"] = 44
        self.results["owui-v12"]["C"] = 54
        self.assertIsNone(verify.choose_pilot(self.results))
        self.results["owui-v12"]["C"] = 53
        self.assertEqual(verify.choose_pilot(self.results), "v12")

    def test_only_criteria_three_through_eight_are_core(self):
        grades = {k: [[2, 1, 0, 1, 0, 0, 1, 2, 2, 1]] * 3 for k in "cdr"}
        self.assertEqual(verify.pilot_totals([["c"], ["d"], ["r"]], grades, True),
                         {"C": 30, "D": 30, "R": 30, "core": 12, "route": True})
