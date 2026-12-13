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
        self.request = turn("skill", {"name": "striker"}, (skill / "SKILL.md").read_text(encoding="utf-8"))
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
