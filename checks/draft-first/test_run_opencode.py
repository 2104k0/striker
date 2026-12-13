"""Check the per-process configuration, without invoking any model."""

from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_opencode


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.base = {"provider": {"example": {"name": "Example"}}}
        self.root = Path("/home/demo/repo")
        self.skill = Path("/home/demo/striker/striker")

    def test_limited_capture_and_late_only_edits_are_visible(self):
        definite = [b'{"type":"step_start"}', b'{"type":"text"}', b'{"type":"step_finish"}']
        record = {"source_first": [2], "checkpoints": [2], "changed": True, "edit_intervals": 0}
        with redirect_stderr(StringIO()) as out:
            run_opencode.warn_about_progress(definite)
            run_opencode.warn_about_review(record | {"changed": False})
            run_opencode.warn_about_review(record | {"edit_intervals": 1})
            self.assertEqual(out.getvalue(), "")
            run_opencode.warn_about_progress([b'{"type":"text"}', b'{"type":"tool_use"}'] + definite)
            run_opencode.warn_about_review(record)
            self.assertIn("1 earlier text block", out.getvalue())
            self.assertIn("only after the last card", out.getvalue())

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

    def test_check_only_cleans_temporary_path_and_rejects_extra_catalog_entry(self):
        args = SimpleNamespace(question="Plan only", model="unused", direct=True, check_only=True)
        inventory = [{"name": "customize-opencode"},
                     {"name": "striker", "location": str(run_opencode.audit.SKILL / "SKILL.md")}]
        with tempfile.TemporaryDirectory() as root:
            with patch.object(run_opencode.shutil, "which", return_value="unused"), \
                    patch.object(Path, "cwd", return_value=self.root), \
                    patch.dict(run_opencode.os.environ, {}, clear=True), \
                    patch.object(tempfile, "gettempdir", return_value=root), \
                    patch.object(run_opencode, "inventory", return_value=inventory), \
                    patch.object(run_opencode, "invoke") as invoke, redirect_stderr(StringIO()):
                run_opencode.run(args)
                self.assertEqual(list(Path(root).iterdir()), [])
                inventory.append({"name": "unrelated"})
                with self.assertRaisesRegex(ValueError, "Unexpected skill inventory"):
                    run_opencode.run(args)
                self.assertEqual(list(Path(root).iterdir()), [])
                invoke.assert_not_called()
