"""Check the exact denied globs on otherwise unexposed histories."""
import unittest

import verify


class DisclosureChecks(unittest.TestCase):
    def test_denial_is_not_a_blanket_exemption(self):
        path = verify.ROOT / "rg" / "b01.json"
        data = verify.load(path)
        verify.ordinary_visibility(data)
        for changes in ({"observed_striker": False}, {"skill_in_messages": 0},
                        {"empty_path_disclosure": {}}, {"skill_calls": ["striker"]},
                        {"catalog": ["customize-opencode", "striker"]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                verify.ordinary_visibility(data | changes)
        denial = next(t for s in data["steps"] for t in s["tools"] if "refusal_sha256" in t)
        denial["ok"] = True
        with self.assertRaises(ValueError):
            verify.ordinary_visibility(data)
