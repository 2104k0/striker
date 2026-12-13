"""Black-box checks for Striker's optional, read-only linter."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1] / "striker"
FRAMING = ["01-framing/04.md", "01-framing/01-outcome.md", "01-framing/02.md", "01-framing/03.md"]
CONDITIONS = "01-framing/05-critical-conditions.md"
DECISION = ["decision/01-boundary.md", "decision/02-rivals.md", "decision/03-probe.md", "decision/04-sequence.md"]
REPOSITORY = [
    "repository/01-path.md", "repository/02-ownership.md", "repository/02b-inputs.md",
    "repository/03-invariant.md",
    "repository/04-rival.md", "repository/05-contract.md",
    "repository/05b-operation.md", "repository/06-failure.md",
    "repository/07-resources.md", "repository/08-oracle.md", "repository/09-delivery.md",
    "repository/10-objection.md", "repository/11-closure.md",
]
COMPACT = ["compact/01-scope.md", "compact/02-decisive-check.md"]
FINAL = "final-review.md"
ANSWER = "Откат сохраняет исходный CSV.\n"


def record(card, **overrides):
    fields = {
        "Status": "confirmed",
        "Basis": "derived",
        "Target": f"answer: {ANSWER.strip()}",
        "Check": "Traced a valid row followed by invalid input through the proposed export.",
        "Result": "The original CSV stays in place until the staged export succeeds.",
    }
    fields.update(overrides)
    return "\n## " + card + "\n" + "\n".join(f"{key}: {value}" for key, value in fields.items()) + "\n"


def journal(mode="compact", directions="compact", *, protocol=None):
    version = "" if protocol is None else f"Protocol: {protocol}\n"
    return (
        "# Striker review log\n\n## Route\n"
        f"{version}"
        f"Mode: {mode}\nDirections: {directions}\n"
        "Reason: Check the release behavior stated in the request.\n"
    )


class ReviewLintTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="striker-file-review-")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.answer = self.root / "answer.md"
        self.log = self.root / "review-log.md"
        self.answer.write_bytes(ANSWER.encode("utf-8"))

    def run_lint(self, *args, skill=SKILL):
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(skill / "scripts/review.py"), *args],
            capture_output=True, encoding="utf-8", timeout=10,
        )

    def run_journal(self, content):
        self.log.write_bytes(content.encode("utf-8"))
        return self.run_lint("--answer", str(self.answer))

    def assert_rejected(self, content, message):
        result = self.run_journal(content)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)

    def full_v2(self, **conditions):
        return (
            journal("full", "framing", protocol=2)
            + "".join(map(record, FRAMING))
            + record(CONDITIONS, **conditions)
        )

    def test_routes_ignore_unlinked_markdown(self):
        clone = self.root / "striker"
        shutil.copytree(SKILL, clone)
        (clone / "references/01-framing/README.md").write_text("Notes only\n", encoding="utf-8")
        result = self.run_lint("--routes", skill=clone)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            "framing: 5", "viability: 5", "tradeoffs: 3", "evolution: 4",
            "repository: 13", "decision: 4",
            "compact: 2", "final: 1",
        ])

    def test_compact_is_read_only_and_accepts_unicode_and_crlf(self):
        content = (journal(protocol=2) + "".join(record(k) for k in [*COMPACT, FINAL])).replace("\n", "\r\n")
        before = self.answer.read_bytes()
        result = self.run_journal(content)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.answer.read_bytes(), before)
        self.assertEqual(self.log.read_bytes(), content.encode("utf-8"))

    def test_legacy_island_heading_is_accepted(self):
        content = journal().replace("# Striker review log", "# Island review log", 1)
        result = self.run_journal(content + "".join(map(record, [*COMPACT, FINAL])))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_full_starts_with_ambiguity(self):
        start = journal("full", "framing")
        self.assert_rejected(start + record("01-framing/01-outcome.md"), "Expected 01-framing/04.md")
        result = self.run_journal(start + "".join(record(k) for k in [*FRAMING, FINAL]))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_skipped_card_and_missing_final_rejected(self):
        self.assert_rejected(journal() + record(COMPACT[0]) + record(FINAL), "Complete compact/02")
        self.assert_rejected(journal() + "".join(map(record, COMPACT)), "Missing final review")

    def test_placeholder_receipts_rejected(self):
        first = record(COMPACT[0], Target="answer: x", Check="y", Result="z")
        self.assert_rejected(journal() + first, "needs a concrete entry")

    def test_corrected_needs_real_change(self):
        self.assert_rejected(
            journal() + record(COMPACT[0], Status="corrected", Before="20 GiB", After="20  GiB"),
            "needs a real change",
        )

    def test_unresolved_final_needs_present_qualification(self):
        checked = journal() + "".join(map(record, COMPACT))
        self.assert_rejected(checked + record(FINAL, Status="unresolved"), "Missing Qualifier")
        self.assert_rejected(
            checked + record(FINAL, Status="unresolved", Qualifier="Отдельный замер пока не проведён."),
            "excerpt is missing",
        )

    def test_revision_requires_a_new_final_record(self):
        checked = journal() + "".join(record(k) for k in [*COMPACT, FINAL])
        revised = checked + "\n## Revision\nReason: Clarified the scope of the rollback guarantee.\n"
        self.assert_rejected(revised, "Missing final review")
        result = self.run_journal(revised + record(FINAL))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_new_direction_after_final_requires_reviewing_again(self):
        checked = journal() + "".join(record(k) for k in [*COMPACT, FINAL])
        expanded = checked + "\n## Route update\nAdd: framing\nReason: The requirements now affect several stages.\n"
        self.assert_rejected(expanded + record(FINAL), "Complete 01-framing/04.md")
        result = self.run_journal(expanded + "".join(record(k) for k in [*FRAMING, FINAL]))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_log_does_not_create_new_state(self):
        result = self.run_lint("--answer", str(self.answer))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.log.exists())

    def test_new_full_run_requires_the_condition_card_and_declarations(self):
        earlier = journal("full", "framing", protocol=2) + "".join(map(record, FRAMING))
        self.assert_rejected(earlier + record(FINAL), f"Complete {CONDITIONS}")
        self.assert_rejected(self.full_v2() + record(FINAL), "Declare the decisive conditions")

    def test_every_registered_condition_requires_a_current_finding(self):
        log = self.full_v2(**{
            "Condition C1": "A late malformed record must leave the original CSV intact.",
            "Condition C2": "A valid upload must replace the old CSV in one visible change.",
        })
        self.assert_rejected(
            log + record(FINAL, C1="supported | The malformed last row leaves the original CSV intact."),
            "Conditions still need a current finding: C2",
        )
        result = self.run_journal(log + record(
            FINAL,
            C1="supported | Checked that malformed input leaves the original CSV in place.",
            C2="supported | Traced successful publication through atomic replacement.",
        ))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_conditional_requires_the_public_qualification(self):
        log = self.full_v2(**{"Condition C1": "The rollback needs a verified exit time."})
        qualifier = "Развёртывание откладывается до замера времени отката."
        final = record(FINAL, C1=f"conditional | {qualifier}")
        self.assert_rejected(log + final, "qualification for C1 is missing")
        self.answer.write_bytes((ANSWER + qualifier + "\n").encode("utf-8"))
        result = self.run_journal(log + final)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_revised_premise_requires_new_evidence(self):
        log = self.full_v2(**{"Condition C1": "The chosen runtime must load the target artifact."})
        checked = log + record(FINAL, C1="supported | Ran the load test on the existing runtime.")
        changed = checked + "\n## Revision\nReason: Switched runtimes.\nC1: recheck | Different runtime.\n"
        self.assert_rejected(changed + record(FINAL), "Conditions still need a current finding: C1")
        result = self.run_journal(changed + record(
            FINAL, C1="supported | Ran the same load test on the replacement runtime.",
        ))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_final_can_discover_and_check_a_missed_requirement(self):
        log = self.full_v2(**{
            "Condition C1": "The old CSV must be retained for malformed input.",
            "C1": "supported | Traced late validation failure before publication.",
        })
        result = self.run_journal(log + record(FINAL, **{
            "Condition C2": "The user requires named evidence for the rollback result.",
            "C2": "supported | The final answer states what happens to the original CSV.",
        }))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_condition_findings_must_use_declared_ids_and_evidence(self):
        log = self.full_v2(**{"Condition C1": "A clean run must publish the replacement."})
        self.assert_rejected(
            log + record(FINAL, C2="supported | Confirmed publication through replacement."),
            "C2 has not been declared",
        )
        self.assert_rejected(log + record(FINAL, C1="supported | all good"), "needs concrete supporting evidence")

    def decision(self, **updates):
        fields = {"Condition C1": "A failed conversion must not replace the input."}
        fields.update(updates)
        return journal("decision", "decision", protocol=3) + record(DECISION[0], **fields)

    def test_decision_needs_its_own_route_and_protocol(self):
        for version in (None, 1, 2):
            self.assert_rejected(journal("decision", "decision", protocol=version), "Protocol: 3")
        self.assert_rejected(journal("decision", "decision, framing", protocol=3), "Directions: decision")
        self.assert_rejected(journal("full", "framing, decision", protocol=3), "Full directions")
        self.assert_rejected(journal("decision", "decision", protocol=3) + record(DECISION[0]),
                             "Declare the decisive conditions")

    def test_decision_checks_are_ordered_and_conditions_must_close(self):
        self.assert_rejected(self.decision() + record(DECISION[2]), "Expected " + DECISION[1])
        prefix = self.decision() + "".join(map(record, DECISION[1:]))
        self.assert_rejected(prefix + record(FINAL), "current finding: C1")
        self.assert_rejected(prefix + record(FINAL, C1="conditional | Missing fallback test."), "qualification")
        result = self.run_journal(prefix + record(FINAL, C1="supported | Tested an invalid final row."))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("4 direction cards", result.stdout)

    def test_decision_can_add_depth_without_redeclaring_conditions(self):
        expanded = self.decision() + "\n## Route update\nAdd: framing\nReason: Check the migration window.\n"
        self.assert_rejected(expanded + record(FRAMING[0]), "Expected " + DECISION[1])
        prefix = expanded + "".join(map(record, [*DECISION[1:], *FRAMING, CONDITIONS]))
        self.assert_rejected(prefix + record(FINAL), "current finding: C1")
        result = self.run_journal(prefix + record(FINAL, C1="supported | Verified replacement after validation."))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_next_follows_draft_review_and_revision_without_writes(self):
        header = journal("decision", "decision", protocol=3)
        prefix = self.decision() + "".join(map(record, DECISION[1:]))
        finished = prefix + record(FINAL, C1="supported | Checked the staged replacement.")
        revised = finished + "\n## Revision\nReason: Changed target.\nC1: recheck | New destination.\n"
        for log, expected in [
            (header, "references/" + DECISION[0]),
            (self.decision(), "references/" + DECISION[1]),
            (prefix, "references/" + FINAL),
            (finished, "complete"),
            (revised, "references/" + FINAL),
            (journal("full", "framing") + "".join(map(record, FRAMING)), "references/" + FINAL),
            (journal(protocol=2) + record(COMPACT[0]), "references/" + COMPACT[1]),
        ]:
            with self.subTest(expected=expected):
                self.log.write_bytes(log.encode())
                result = self.run_lint("--next", str(self.answer))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
                self.assertEqual(self.log.read_bytes(), log.encode())
                self.assertEqual(self.answer.read_bytes(), ANSWER.encode())

    def test_next_does_not_skip_incomplete_or_stale_records(self):
        bad = [
            (self.decision() + "\n## " + DECISION[1] + "\nStatus: confirmed\n", "Missing Basis"),
            (journal(protocol=3) + record(COMPACT[0], Target="forgot the prefix"), "prefixed"),
            (journal(protocol=3) + "".join(map(record, COMPACT)) + record(FINAL, Target="answer: stale text"),
             "excerpt is missing"),
        ]
        for log, message in bad:
            self.log.write_bytes(log.encode())
            result = self.run_lint("--next", str(self.answer))
            self.assertEqual(result.returncode, 2)
            self.assertIn(message, result.stderr)
            self.assertEqual(self.log.read_bytes(), log.encode())

    def test_next_checks_current_quotes_but_not_superseded_draft_text(self):
        changed = record(DECISION[1], Status="corrected", Before="first draft", After="intermediate wording")
        self.log.write_bytes((self.decision() + changed).encode())
        result = self.run_lint("--next", str(self.answer))
        self.assertIn("latest excerpt is missing", result.stderr)
        replaced = record(DECISION[2], Status="corrected", Before="intermediate wording", After=ANSWER.strip())
        self.log.write_bytes((self.decision() + changed + replaced).encode())
        result = self.run_lint("--next", str(self.answer))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "references/" + DECISION[3])
        self.log.write_bytes(self.decision(C1="conditional | An absent qualification.").encode())
        result = self.run_lint("--next", str(self.answer))
        self.assertIn("qualification for C1 is missing", result.stderr)

    def test_next_catches_missing_correction_and_redeclared_finding_before_advancing(self):
        for fields, message in [
            ({"Status": "corrected"}, "Missing Before"),
            ({"Status": "corrected", "Before": "old wording"}, "Missing After"),
            ({"Condition C1": "supported | Inspected the staged export."}, "duplicate condition"),
        ]:
            with self.subTest(message=message):
                self.log.write_bytes((self.decision() + record(DECISION[1], **fields)).encode())
                result = self.run_lint("--next", str(self.answer))
                self.assertEqual(result.returncode, 2)
                self.assertIn(message, result.stderr)
                self.assertEqual(result.stdout, "")

    def test_typographic_condition_separators_preserve_evidence_checks(self):
        prefix = self.decision() + "".join(map(record, DECISION[1:]))
        for sep in (" | ", " — ", " – "):
            result = self.run_journal(prefix + record(FINAL, C1="supported" + sep + "Checked a | b columns."))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assert_rejected(prefix + record(FINAL, C1="supported" + sep + "all good"), "supporting evidence")
            self.assert_rejected(prefix + record(FINAL, C1="conditional" + sep + "Missing text."), "qualification")
        self.assert_rejected(prefix + record(FINAL, C1="supported no separator"), "valid condition status")

    def repository(self):
        return journal("repository", "repository", protocol=4) + record(
            REPOSITORY[0], **{"Condition C1": "Uncommitted changes must not displace a valid export."},
        )

    def test_truncated_repository_chain_cannot_report_success(self):
        clone = self.root / "striker"
        shutil.copytree(SKILL, clone)
        second = clone / "references" / REPOSITORY[1]
        text = second.read_text(encoding="utf-8")
        second.write_text(text.replace("[Next card]", "[Next]"), encoding="utf-8")
        prefix = self.repository() + record(REPOSITORY[1])
        self.log.write_text(prefix + record(FINAL, C1="supported | Exercised failed writes."),
                            encoding="utf-8")
        for args in (["--routes"], ["--next", str(self.answer)], ["--answer", str(self.answer)]):
            result = self.run_lint(*args, skill=clone)
            self.assertEqual(result.returncode, 2)
            self.assertIn("repository: expected 13 linked cards, found 2", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_repository_has_its_own_route_and_requires_conditions(self):
        for version in (None, 1, 2, 3):
            self.assert_rejected(journal("repository", "repository", protocol=version), "Protocol: 4")
        self.assert_rejected(journal("repository", "framing", protocol=4), "Directions: repository")
        self.assert_rejected(journal("full", "framing, repository", protocol=3), "Full directions")
        self.assert_rejected(journal("decision", "decision", protocol=4), "reserved for")
        self.assert_rejected(
            journal("repository", "repository", protocol=4) + record(REPOSITORY[0]),
            "Declare the decisive conditions",
        )
        self.assert_rejected(self.repository() + record(REPOSITORY[2]), "Expected " + REPOSITORY[1])
        self.assert_rejected(self.repository() + record(FINAL), "Complete " + REPOSITORY[1])

    def test_repository_next_visits_every_card_then_closes_conditions(self):
        prefix = journal("repository", "repository", protocol=4)
        for card in [*REPOSITORY, FINAL]:
            self.log.write_text(prefix, encoding="utf-8")
            step = self.run_lint("--next", str(self.answer))
            self.assertEqual(step.returncode, 0, step.stderr)
            self.assertEqual(step.stdout.strip(), "references/" + card)
            if card == REPOSITORY[0]:
                prefix = self.repository()
            elif card != FINAL:
                prefix += record(card)
        self.assert_rejected(prefix + record(FINAL), "current finding: C1")
        self.assert_rejected(prefix + record(FINAL, C1="conditional | Not in the text."), "qualification")
        accepted = prefix + record(FINAL, C1="supported | Exercised failed writes on the staged copy.")
        result = self.run_journal(accepted)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("13 direction cards", result.stdout)
        self.assertEqual(self.run_lint("--next", str(self.answer)).stdout.strip(), "complete")

    def test_repository_final_must_refresh_supported_findings_and_anchor_answer(self):
        early = record(REPOSITORY[1], C1="supported | Inspected the original save operation.")
        prefix = self.repository() + early + "".join(map(record, REPOSITORY[2:]))
        self.assert_rejected(prefix + record(FINAL), "Refresh every condition at final review: C1")
        self.assert_rejected(
            prefix + record(FINAL, Target="request: unverifiable", C1="supported | Inspected latest draft."),
            "current answer excerpt",
        )
        self.assert_rejected(
            prefix + record(FINAL, Target="answer: obsolete", C1="supported | Inspected latest draft."),
            "excerpt is missing",
        )

    def test_rewording_a_qualification_requires_an_updated_condition(self):
        old = record(REPOSITORY[1], C1="conditional | Earlier qualification.")
        for fields, valid in [
            ({}, False),
            ({"C1": "conditional | " + ANSWER.strip()}, True),
            ({"C1": "recheck | Affected wording changed."}, True),
        ]:
            text = self.repository() + old + record(REPOSITORY[2], **fields)
            self.log.write_text(text, encoding="utf-8")
            step = self.run_lint("--next", str(self.answer))
            if valid:
                self.assertEqual(step.returncode, 0, step.stderr)
            else:
                self.assertEqual(step.returncode, 2)
                self.assertIn("qualification for C1", step.stderr)

    def test_repository_rejects_reordered_chain_even_when_complete(self):
        clone = self.root / "striker"
        shutil.copytree(SKILL, clone)
        # Keep all 13 files reachable but swap cards two and three.
        names = [Path(p).name for p in REPOSITORY[:4]]
        for i, j in ((0, 2), (2, 1), (1, 3)):
            card = clone / "references" / REPOSITORY[i]
            content = card.read_text(encoding="utf-8")
            card.write_text(content.replace(f"]({names[i + 1]})", f"]({names[j]})"), encoding="utf-8")
        result = self.run_lint("--routes", skill=clone)
        self.assertEqual(result.returncode, 2)
        self.assertIn("fixed order", result.stderr)

    def test_repository_rejects_route_expansion(self):
        extra = "\n## Route update\nAdd: framing\nReason: Check an external dependency.\n"
        self.assert_rejected(self.repository() + extra, "fixed order")
        prefix = self.repository() + "".join(map(record, REPOSITORY[1:]))
        self.assert_rejected(prefix + extra, "fixed order")

    def test_protocol_three_keeps_both_original_routes(self):
        for log in (journal(protocol=3) + "".join(map(record, [*COMPACT, FINAL])),
                    self.full_v2(**{"Condition C1": "Preserve input data."}).replace("Protocol: 2", "Protocol: 3")
                    + record(FINAL, C1="supported | Tested a malformed row.")):
            result = self.run_journal(log)
            self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
