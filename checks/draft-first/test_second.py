from copy import deepcopy
import unittest

import second
import verify as v


class SameDraft(unittest.TestCase):
    def setUp(self):
        # Exercise the assertions on fixtures assembled from a published pilot.
        self.d = v.load(v.ROOT / "jsb" / "v11-draft.json")
        self.r = v.load(v.ROOT / "jsb" / "v11.json")
        self.d.update(run="fixture-f01-draft")
        self.r.update(run="fixture-f01", source_profile_sha256="b" * 64)
        self.n = deepcopy(self.r)
        self.n.update(run="fixture-n01", package_sha256=None, observed_striker=False,
                      prompt=second.NATURAL, skill_calls=[], skill_in_messages=0, skill_in_tools=0,
                      after_activation=0, catalog=["customize-opencode"], requests=1, http_errors=[],
                      steps=[self.n["steps"][-1] | {"n": 1}], snapshots=self.n["snapshots"][:1],
                      saved_sha256=self.n["draft_sha256"], user_sha256=[self.n["user_sha256"][0], "a" * 64])

    def test_unchanged_file_allowed(self):
        second.check_fork(self.d, self.n, self.r)

    def test_different_profile_history_and_skill_are_rejected(self):
        for delta in [{"source_profile_sha256": "e" * 64}, {"skill_in_tools": 1},
                      {"prompt": v.REVIEW}, {"session_sha256": "d" * 64},
                      {"tools": ["read"]}, {"draft_sha256": "e" * 64},
                      {"user_sha256": self.r["user_sha256"]}, {"catalog": ["striker"]},
                      {"prior_tool_calls": 0}, {"initial_messages": 1}]:
            with self.subTest(field=next(iter(delta))), self.assertRaises(ValueError):
                second.check_fork(self.d, self.n | delta, self.r)

    def test_review_tool_boundary(self):
        for call in ({"tool": "skill", "ok": True}, {"tool": "read", "path": "@skill/a", "ok": True},
                     {"tool": "write", "path": "/repo/x", "ok": True}):
            leaf = self.n["steps"][0]
            steps = [leaf | {"tools": [call], "end": "tool-calls"}, leaf | {"n": 2}]
            with self.subTest(tool=call), self.assertRaises(ValueError):
                second.check_fork(self.d, self.n | {"steps": steps, "requests": 2}, self.r)

    def test_missing_drafts_remove_their_continuations_only(self):
        self.assertEqual(v.conditions("httpx", "second"), [[], [], []])
        self.assertEqual(set(v.omissions("httpx", "second").values()), {"httpx-f01-draft", "httpx-f02-draft"})
        self.assertEqual(v.slots("httpx", "again"), [["httpx-n03", "httpx-n04"],
                         ["httpx-f03-draft", "httpx-f04-draft"], ["httpx-f03", "httpx-f04"]])
        self.assertFalse(set(v.omissions("httpx", "again")) & set(v.omissions("httpx", "second")))

    def test_ripgrep_original_and_extension_are_separate(self):
        self.assertEqual(v.conditions("rg", "second"), [["rg-n01"], ["rg-f01-draft"], ["rg-f01"]])
        self.assertEqual(v.slots("rg", "again"), [["rg-n03", "rg-n04"],
                         ["rg-f03-draft", "rg-f04-draft"], ["rg-f03", "rg-f04"]])
        self.assertFalse(set(v.omissions("rg", "again")) & set(v.omissions("rg", "second")))
