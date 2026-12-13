"""Check the per-process configuration, without invoking any model."""

from pathlib import Path
import unittest

import run_opencode


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.base = {"provider": {"example": {"name": "Example"}}}
        self.root = Path("/home/demo/repo")
        self.skill = Path("/home/demo/striker/striker")

    def test_planner_without_skill_or_edits(self):
        config = run_opencode.config(self.base, self.root)
        self.assertNotIn("skills", config)
        self.assertNotIn("edit", config["permission"])
        self.assertEqual(config["permission"]["*"], "deny")
        self.assertEqual(set(config["agent"]), {"plan"})

    def test_only_one_relative_write_target(self):
        cfg = run_opencode.config(self.base, self.root, self.skill, Path("/tmp/private dir/answer.md"))
        self.assertEqual(cfg["permission"]["edit"], {"*": "deny", "../../../tmp/private dir/answer.md": "allow"})
        self.assertEqual(cfg["skills"]["paths"], [str(self.skill)])
        self.assertEqual(cfg["provider"], self.base["provider"])
        self.assertEqual(list(self.base), ["provider"])

    def test_refuse_project_or_wildcard(self):
        for path in ("/home/demo/repo/answer.md", "/tmp/*/answer.md", "/tmp/[id]/answer.md", "/tmp/other.md"):
            with self.assertRaises(ValueError):
                run_opencode.config(self.base, self.root, self.skill, Path(path))
