"""Compare pytest's --trace entry and post-mortem entry across two attempts.

Noninteractive: replace the debugger at its boundary with an event recorder.
The dispatcher, hooks, wrappers and call reports are from the pinned revision.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


TEST = """
from pathlib import Path

attempt = 0

def test_sample():
    global attempt
    attempt += 1
    with Path("events").open("a") as stream:
        print("call" + str(attempt), file=stream)
    assert attempt == 2
"""


HOOK = """
from pathlib import Path
import pytest
from _pytest import debugging
from _pytest.runner import runtestprotocol


def event(s):
    with Path("events").open("a") as stream:
        print(s, file=stream)


class RecordingDebugger:
    def runcall(self, fn):
        event("trace")
        return fn()


def pytest_sessionstart(session):
    debugging.pytestPDB._init_pdb = staticmethod(lambda method: RecordingDebugger())
    debugging._enter_pdb = lambda *args, **kw: event("postmortem")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    bare = item.obj
    for i, boundary in enumerate((item.parent, nextitem)):
        reports = runtestprotocol(item, log=bool(i), nextitem=boundary)
        call = next(r for r in reports if r.when == "call")
        event(call.outcome)
        if RESTORE:
            item.obj = bare
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    return True
"""

DRIVER = """
import json,sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["-q", "test_case.py", *sys.argv[2:]]))
"""


def run(flag, restore):
    with tempfile.TemporaryDirectory() as folder:
        wd = Path(folder)
        (wd / "test_case.py").write_text(TEST)
        (wd / "conftest.py").write_text(f"RESTORE={restore!r}\n" + HOOK)
        result = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER,
             json.dumps([os.path.abspath(p) for p in sys.path]), *([flag] if flag else [])],
            cwd=wd, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        assert result.returncode == 0, (result.stdout, result.stderr)
        events = " ".join((wd / "events").read_text().splitlines())
        print(flag or "plain", restore, events)
        return events


if __name__ == "__main__":
    assert run(None, False) == "call1 failed call2 passed"
    assert run("--pdb", False) == "call1 postmortem failed call2 passed"
    assert run("--trace", False) == "trace call1 failed trace trace call2 passed"
    assert run("--trace", True) == "trace call1 failed trace call2 passed"
