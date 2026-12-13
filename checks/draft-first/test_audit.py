"""Small artificial events exercise the parser, not model behaviour."""

import json
import unittest

import audit


def event(kind, **part):
    return json.dumps({"type": kind, "sessionID": "ses_local", "part": part})


def turn(name, args, output="ok", status="completed"):
    return [
        event("step_start"),
        event("tool_use", tool=name, state={"input": args, "status": status, "output": output}),
        event("step_finish", reason="tool-calls"),
    ]


def reply(text):
    return [event("step_start"), event("text", text=text), event("step_finish", reason="stop")]


class TraceTests(unittest.TestCase):
    def setUp(self):
        skill = audit.SKILL
        self.path = "/review/answer.md"
        self.plan = reply("Complete plan")
        self.request = turn("skill", {"name": "striker"}, (skill / "SKILL.md").read_text(encoding="utf-8")
                            + "\nBase directory for this skill: /path/striker\n")
        self.working = turn("read", {"filePath": self.path}, "<content>\n1: Complete plan\n</content>")
        self.final_read = turn("read", {"filePath": self.path}, "<content>\n1: Better plan\n</content>")
        self.write = turn("write", {"filePath": self.path, "content": "Complete plan"})
        self.edit = turn("edit", {"filePath": self.path, "oldString": "Complete", "newString": "Better"})
        self.cards = []
        for key in audit.card_routes(skill):
            content = (skill / "references" / key).read_text(encoding="utf-8")
            rendered = "\n".join(f"{n}: {line}" for n, line in enumerate(content.splitlines(), 1))
            self.cards += turn("read", {"filePath": "/path/striker/references/" + key},
                               "<content>\n" + rendered + "\n</content>")
        self.review = self.request + self.working + self.cards + self.edit + self.final_read + reply("Different chat")

    def test_two_stage(self):
        result = audit.audit(self.plan, self.review, b"Better plan", self.path)
        self.assertTrue(result["changed"] and result["read_after_edits"])
        self.assertFalse(result["chat_matches"])
        self.assertEqual((result["cards"], result["card_turns"], result["writes"]), (14, 14, 1))

    def test_project_and_skill_may_share_the_last_path_component(self):
        src = turn("read", {"filePath": "/project/striker/src/lib.rs"})
        audit.audit(src + self.plan, src + self.review, b"Better plan", self.path)
        forbidden = turn("read", {"filePath": "/path/sub/../striker/SKILL.md"})
        with self.assertRaisesRegex(ValueError, "Skill path"):
            audit.audit(forbidden + self.plan, self.review, b"Better plan", self.path)

    def test_source_intervals_not_certified_by_card_count(self):
        missing = audit.audit(self.plan, self.review, b"Better plan", self.path)
        self.assertEqual(missing["checkpoints"], [2, 7, 10, 12])
        self.assertEqual(missing["source_in_interval"], [])
        src = turn("read", {"filePath": "/project/striker/src/lib.rs"})
        # Each synthetic turn has three events. Read source first after card 2,
        # but consult the answer first after card 7.
        deck = self.cards[:6] + src + self.cards[6:21] + self.working + src + self.cards[21:]
        events = self.request + self.working + deck + self.edit + self.final_read + reply("x")
        detail = audit.audit(self.plan, events, b"Better plan", self.path)
        self.assertEqual(detail["source_first"], [2])
        self.assertEqual(detail["source_in_interval"], [2, 7])

    def test_direct_and_chat_mismatch(self):
        result = audit.audit(None, self.request + self.write + self.review[3:], b"Better plan", self.path)
        self.assertFalse(result["chat_matches"])
        self.assertEqual(result["draft_sha256"], audit.digest("Complete plan"))

    def test_no_pre_card_rewrite_even_in_direct_mode(self):
        with self.assertRaisesRegex(ValueError, "changed before"):
            audit.audit(None, self.request + self.write + self.edit + self.review[3:], b"Better plan", self.path)

    def test_full_reads_before_and_after(self):
        for changed in ("Complete plan", "Better plan"):
            with self.assertRaisesRegex(ValueError, "Missing full read"):
                audit.audit(self.plan, [x.replace(changed, "truncated") for x in self.review],
                            b"Better plan", self.path)

    def test_read_between_cards_does_not_prove_delivery(self):
        old = self.request + self.working + self.cards + reply("Complete plan")
        edited = (self.request + self.working + self.cards[:-3] + self.edit
                  + self.final_read + self.cards[-3:] + reply("Better plan"))
        for events, saved in ((old, b"Complete plan"), (edited, b"Better plan")):
            with self.assertRaisesRegex(ValueError, "after final card"):
                audit.audit(self.plan, events, saved, self.path)

    def test_explicit_final_read_accepts_an_unchanged_review(self):
        events = self.request + self.working + self.cards + self.working + reply("Complete plan")
        result = audit.audit(self.plan, events, b"Complete plan", self.path)
        self.assertFalse(result["changed"])
        self.assertTrue(result["chat_matches"])

    def test_chunked_read_of_large_plans(self):
        def read(number, line):
            return turn("read", {"filePath": self.path, "offset": number},
                        f"<content>\n{number}: {line}\n</content>")

        draft = reply("first\nsecond")
        first = read(1, "first")
        second = read(2, "second")
        last = read(2, "last")
        self.edit = turn("edit", {"filePath": self.path, "oldString": "second", "newString": "last"})
        review = self.request + first + second + self.cards + self.edit + first + last + reply("new")
        result = audit.audit(draft, review, b"first\nlast", self.path)
        self.assertTrue(result["changed"])
        for bad in (self.request + first + self.cards + self.edit + first + last,
                    self.request + first + second + self.cards + self.edit + last,
                    self.request + first + second + self.cards + self.edit + first + second):
            with self.assertRaisesRegex(ValueError, "Missing full read"):
                audit.audit(draft, bad + reply("new"), b"first\nlast", self.path)

    def test_incomplete_or_inconsistent_ranges(self):
        for parts in ([], [(1, 2, 3)], [(2, 3, 3)], [(1, 1, 3), (3, 3, 3)],
                      [(1, 1, 2), (2, 3, 3)], [(0, 3, 3)], [(1, 4, 3)]):
            self.assertFalse(audit.complete(parts))
        self.assertTrue(audit.complete([(2, 3, 3), (1, 2, 3)]))
        short = "<content>\n1: first\n\n(Showing lines 1-1 of 2. Use offset=2 to continue.)"
        self.assertFalse(audit.shows_text(short, "first"))
        self.assertFalse(audit.shows_text("<content>\n1: first\n2: second\n", "first"))
        self.assertIsNone(audit.matching_range("<content>\n1: a\n3: c\n", "a\nb\nc"))
        self.assertTrue(audit.shows_text("<content>\n1: a\n2: \n3: c\n", "a\r\n\r\nc\n"))

    def test_snapshot_matches_bytes_not_rendering(self):
        with self.assertRaisesRegex(ValueError, "snapshot"):
            audit.audit(self.plan, self.review, b"Better plan", self.path, snapshot=b"Complete plan\\n")

    def test_missing_draft_or_early_card(self):
        with self.assertRaises(ValueError):
            audit.audit(None, self.review, b"Better plan", self.path)
        with self.assertRaises(ValueError):
            audit.audit(self.plan, self.request + self.cards + self.working + reply("x"), b"x", self.path)

    def test_reject_contamination(self):
        with self.assertRaises(ValueError):
            audit.catalog(["customize-opencode", "striker"], False)
        with self.assertRaises(ValueError):
            audit.audit(self.request + self.plan, self.review, b"x", self.path)
        with self.assertRaises(ValueError):
            audit.audit(self.plan, [x.replace("ses_local", "ses_other") for x in self.review], b"x", self.path)

    def test_reject_early_or_off_target_edits(self):
        with self.assertRaises(ValueError):
            audit.audit(self.plan, self.edit + self.review, b"x", self.path)
        changed = [line.replace(self.path, "/repo/untouched") for line in self.edit]
        with self.assertRaises(ValueError):
            audit.audit(self.plan, changed + self.review, b"x", self.path)

    def test_first_card_and_second_in_same_turn(self):
        batched = self.cards[:2] + self.cards[4:]
        review = self.request + self.working + batched + self.edit + self.working + reply("x")
        with self.assertRaises(ValueError):
            audit.audit(self.plan, review, b"x", self.path)

    def test_out_of_order_or_partial(self):
        for changed in (
            self.cards[3:6] + self.cards[:3] + self.cards[6:],
            [line.replace("<content>", "<truncated>", 1) for line in self.cards],
            self.cards[:-3],
        ):
            with self.assertRaises(ValueError):
                audit.audit(self.plan, self.request + self.working + changed + reply("x"), b"x", self.path)
