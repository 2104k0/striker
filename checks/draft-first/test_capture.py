"""Synthetic event fragments exercise the exporter, not plan quality."""

import json
from pathlib import Path
import tempfile
import unittest

import capture


def event(kind, session="ses_test", **part):
    return json.dumps({"type": kind, "part": part, "sessionID": session})


FINISHED = [
    event("step_start"),
    event("text", text="Progress only"),
    event("tool_use", tool="read", state={"output": "not part of answer"}),
    event("step_finish", reason="tool-calls"),
    event("step_start"),
    event("text", text="Обновление\n\n**текст**"),
    event("step_finish", reason="stop"),
]


class ExportTests(unittest.TestCase):
    def test_only_final_text_byte_for_byte(self):
        session, text = capture.capture(FINISHED)
        self.assertEqual(session, "ses_test")
        self.assertEqual(text, "Обновление\n\n**текст**")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            repo = root / "repo"
            repo.mkdir()
            target = capture.save(text, root, repo)
            self.assertEqual(target.name, "answer.md")
            self.assertEqual(target.read_bytes(), text.encode())
            self.assertEqual(list(repo.iterdir()), [])
            self.assertNotEqual(capture.save("Another run", root, repo), target)
            self.assertEqual(target.read_bytes(), text.encode())

    def test_reject_incomplete_or_ambiguous_end(self):
        for stream in (
            [],
            FINISHED[:-1],
            FINISHED[:4],
            FINISHED + [event("error")],
            FINISHED[:-1] + [event("step_finish", reason="length")],
            FINISHED[:-1] + [event("step_finish", session="ses_other", reason="stop")],
            FINISHED[:-1] + [event("text", text="another"), FINISHED[-1]],
            FINISHED[:-2] + [event("text", text=" "), FINISHED[-1]],
            FINISHED + FINISHED,
        ):
            with self.subTest(stream=stream):
                with self.assertRaises(ValueError):
                    capture.capture(stream)

    def test_never_write_in_project(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            inside = root / "subdirectory"
            inside.mkdir()
            for parent in (root, inside):
                with self.assertRaises(ValueError):
                    capture.save("draft", parent, root)
            self.assertEqual(list(inside.iterdir()), [])
