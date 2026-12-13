"""Verify evidence for a real draft; constructed mutation tests are not model runs."""
from copy import deepcopy
import json
import unittest

import changes


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.path = changes.ROOT / "jsb/v10.json"
        self.trace = json.loads(self.path.read_bytes())
        self.first = self.path.with_name("v10-draft.md").read_bytes().decode()
        self.edits = json.loads((changes.ROOT / "changes/jsb-v10.json").read_bytes())

    def test_lossless(self):
        versions = changes.checked_versions(self.path, self.trace)
        self.assertEqual(len(versions), len(self.trace["snapshots"]))
        self.assertEqual(versions[0], self.first)
        windows = list(changes.intervals(self.trace))
        self.assertEqual(len(windows), 14)
        self.assertEqual(windows[0][3], 0)
        self.assertEqual(windows[-1][-1], len(versions) - 1)
        self.assertTrue(all(x[-1] == y[-2] for x, y in zip(windows, windows[1:])))

    def test_shared_draft_paths(self):
        for run, partner in [("rg-n01", "rg-f01"), ("httpx-n02", "httpx-f02"),
                             ("jsb-x13", "jsb-f13"), ("owui-x13", "owui-f13")]:
            with self.subTest(run=run):
                a, b = changes.files(run), changes.files(partner)
                self.assertEqual(a[1], b[1])
                self.assertNotEqual(a[0], b[0])
                self.assertNotEqual(a[2], b[2])
        for bad in ("../rg-n01", "rg-b01", "rg-n01-draft"):
            with self.assertRaises(ValueError):
                changes.files(bad)

    def test_wrong_slice_or_modified_text(self):
        for row in ([0, 0, "wrong"], [0, -1, ""], [True, 0, ""], [len(self.first), 1, ""], []):
            with self.assertRaises(ValueError):
                changes.replay(self.first, [row] + self.edits[1:], self.trace["snapshots"])

    def test_missing_or_unverifiable_version(self):
        with self.assertRaises(ValueError):
            changes.replay(self.first, self.edits[1:], self.trace["snapshots"])
        altered = deepcopy(self.trace)
        altered["snapshots"][1]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            changes.checked_versions(self.path, altered)

    def test_do_not_attribute_simultaneous_edit(self):
        altered = deepcopy(self.trace)
        altered["snapshots"][1]["n"] = next(changes.intervals(self.trace))[1]
        with self.assertRaisesRegex(ValueError, "Simultaneous"):
            list(changes.intervals(altered))
