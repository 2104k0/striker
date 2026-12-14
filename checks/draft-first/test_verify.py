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

    def test_recovered_interruption_is_not_a_free_step(self):
        record = {"run": "owui-f14-draft", "phase": "draft", "requests": 37,
                  "steps": [{}] * 36, "http_errors": [{"event": "transport_error", "type": "RemoteProtocolError"}],
                  "empty_interrupted_steps": [{"step": 29, "request": 29, "type": "RemoteProtocolError"}],
                  "answer_sha256": "df9e092263337aa5a4fd0de8bf1fc75042eaabbf0edaa8aa10256ed7c0dff40c"}
        self.assertIsNone(verify.check_interruption(record))
        for changes in ({"requests": 36}, {"steps": [{}] * 37}, {"http_errors": []},
                        {"empty_interrupted_steps": []}, {"run": "owui-f13-draft"},
                        {"phase": "review"}, {"answer_sha256": "d" * 64}):
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, "interruption"):
                    verify.check_interruption(record | changes)

    def test_recovered_control_is_bound_to_its_own_history(self):
        fault = "RemoteProtocolError"
        event = {"step": 31, "request": 31, "type": fault}
        record = {"run": "pytest-b01", "phase": "control", "requests": 41, "steps": [{}] * 40,
                  "http_errors": [{"event": "transport_error", "type": fault}],
                  "empty_interrupted_steps": [event],
                  "answer_sha256": "b1e1318a70b9caa4313c6b4acafcc97b93dc1180f1f2f347fefae58899ee222b"}
        self.assertIsNone(verify.check_interruption(record))
        for changes in ({"empty_interrupted_steps": [event | {"step": 32}]},
                        {"empty_interrupted_steps": [event | {"request": 32}]},
                        {"empty_interrupted_steps": []}, {"run": "pytest-b02"}, {"phase": "draft"},
                        {"steps": [{}] * 41}, {"requests": 40}, {"answer_sha256": "b" * 64}):
            with self.subTest(changes=changes):
                with self.assertRaisesRegex(ValueError, "interruption"):
                    verify.check_interruption(record | changes)

    def test_usage(self):
        self.data["steps"][0]["cached"] = self.data["steps"][0]["input"] + 1
        with self.assertRaises(ValueError):
            self.check(self.data)

    def test_one_run_combinations_are_not_treated_as_new_samples(self):
        rows = [{"means": [10, 9, 10], "alternatives": [-1, 0, 0, 1]},
                {"means": [11, 12, 12], "alternatives": [0, 2]}]
        values = verify.one_run(rows)
        self.assertEqual(len(values), 8)
        self.assertEqual(verify.counts(values), (5, 2, 1))
        self.assertEqual(verify.counts([7e-15, -7e-15]), (0, 2, 0))
        rows[0]["alternatives"].pop()
        with self.assertRaisesRegex(ValueError, "arithmetic"):
            verify.one_run(rows)

    def test_calendar_is_not_a_blanket_system_exception(self):
        record = {"run": "httpx-b02", "phase": "control", "requests": 5, "elapsed_s": 70,
                  "system_sha256": [verify.PLAN_CLOCK[0]], "start_utc": "2026-12-13T23:59:30+00:00"}
        event = {"first_request": 4, "utc": "2026-12-14T00:00:01+00:00",
                 "system_sha256": [verify.PLAN_CLOCK[1]]}
        self.assertEqual(verify.check_calendar(record | {"system_date_transition": event}),
                         verify.check_calendar(record | {"system_sha256": [verify.PLAN_CLOCK[1]]}))
        self.assertNotEqual(verify.check_calendar(record),
                            verify.check_calendar(record | {"system_sha256": ["b" * 64]}))
        with self.assertRaisesRegex(ValueError, "calendar variant"):
            verify.check_calendar(record | {"start_utc": "2026-12-14T00:00:31+00:00"})
        for fields in ({"system_sha256": [verify.REVIEW_CLOCK[1]]},
                       {"first_request": 6}, {"first_request": 1}, {"utc": "2026-12-13T23:59:31+00:00"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                verify.check_calendar(record | {"system_date_transition": event | fields})

    def test_strict_comparison_preserves_pairing(self):
        groups = [["C1", "C2"], ["D1", "D2"], ["R1", "R2"]]
        records = {name: {"observed_striker": name in ("C1", "D2")} for name in sum(groups, [])}
        self.assertEqual(verify.strict_groups(groups, records), [["C2"], ["D1"], ["R1"]])
        self.assertEqual(verify.strict_groups(groups, records, same_history=True), [[], ["D1"], ["R1"]])

    def test_original_failures_do_not_remove_the_extension(self):
        self.assertEqual(verify.conditions("httpx", "confirm"), [["httpx-b01", "httpx-b02"], [], []])
        self.assertEqual(verify.slots("httpx", "long"), [["httpx-b03", "httpx-b04"],
                         ["httpx-f03-draft", "httpx-f04-draft"], ["httpx-f03", "httpx-f04"]])
        self.assertFalse(set(verify.omissions("httpx", "long")) & set(verify.omissions("httpx", "confirm")))
        with self.assertRaisesRegex(ValueError, "Extension"):
            verify.conditions("owui", "long")

    def test_extension_timeout(self):
        for suffix in ("b03", "b04", "f03-draft", "f04", "n03"):
            trial = {"run": "httpx-" + suffix, "registration": verify.EXTENSIONS["httpx"], "request_timeout_ms": 1200000}
            verify.check_timeout(trial)
            rg = trial | {"run": "rg-" + suffix}
            with self.assertRaises(ValueError):
                verify.check_timeout(rg)
            verify.check_timeout(rg | {"registration": verify.EXTENSIONS["rg"]})
            for delta in ({"registration": "a" * 40}, {"request_timeout_ms": 420000}, {"run": "httpx-b02"}):
                with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                    verify.check_timeout(trial | delta)
            with self.assertRaises(ValueError):
                verify.check_timeout({"run": trial["run"]})

    def test_two_missing_drafts_do_not_score_zero(self):
        groups = [["C1", "C2"], [], []]
        grades = {"C1": [[1] * 10], "C2": [[2] * 10]}
        data = {n: {"steps": [{"input": 50, "output": 5}]} for n in grades}
        info = verify.summarize(grades, data, groups)
        self.assertEqual(info["means"], [15, None, None])
        self.assertEqual(info["tokens"], [110, 0, 0])
        self.assertEqual(info["per_plan"], [55, None, None])
        self.assertIsNone(info["relative"])
        self.assertEqual(info["alternatives"], [])
        self.assertEqual(info["pair_gains"], [])

    def test_cost_of_incomplete_series_includes_stopped_attempts(self):
        names = verify.conditions("httpx", "confirm")[0]
        dest = verify.ROOT
        completed = {n: verify.load(dest / "httpx" / (n.split("-")[1] + ".json")) for n in names}
        stopped = {p.stem: verify.load(p) for p in (dest / "stopped").glob("httpx-f0[12]-draft.json")}
        cost = verify.ledger(["httpx"], "confirm", completed, stopped)
        self.assertEqual(cost["known"], 600434 + 607064 + 407006 + 413380)
        self.assertEqual((cost["finished"], cost["stopped"], cost["not_started"]), (2, 2, 2))
        self.assertEqual((cost["calls_with_usage"], cost["calls_unknown"]), (40, 2))
        with self.assertRaisesRegex(ValueError, "Unaccounted"):
            verify.ledger(["httpx"], "confirm", {}, stopped)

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
