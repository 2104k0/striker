"""Reproduce failure boundaries in proposed pytest retries, with the pinned source.

The tiny hook is an instrument for observing existing high-level APIs. It is not
an implementation of retry policy. Each case runs in a fresh process.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET


TESTS = {
    "first": "def test_subject(): pass",
    "next": "def test_subject(): pass",
    "shared": """
@pytest.fixture(scope="module")
def f():
    event("body")
    raise RuntimeError("setup")

def test_subject(f): pass
""",
    "local": """
@pytest.fixture(scope="function")
def f():
    event("body")
    raise RuntimeError("setup")

def test_subject(f): pass
""",
    "sub": """
def test_subject(subtests):
    with subtests.test(msg="trial"):
        assert False
""",
    "plain": "def test_subject(): assert False",
    "xpass": """
@pytest.mark.xfail(strict=True, reason="trial")
def test_subject(): pass
""",
}

PRELUDE = """
from pathlib import Path
import pytest


def event(value):
    with Path("events").open("a", encoding="utf8") as f:
        print(value, file=f)

"""

PROBE = """
from _pytest.runner import runtestprotocol


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if call.when == "setup" and report.failed:
        event(f"in-stack={int(item in item.session._setupstate.stack)}")
    if call.when == "call" and report.failed:
        event(f"call:exc={int(call.excinfo is not None)},xfail={int(hasattr(report, 'wasxfail'))}")
    return report


def pytest_exception_interact(report):
    event(f"interact={type(report).__name__}")


def pytest_runtest_logreport(report):
    if type(report).__name__ == "SubtestReport":
        event(f"sub={report.outcome}")


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    if item.name != "test_subject":
        return None
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    boundary = nextitem if MODE == "next" else item.parent
    reports = runtestprotocol(item, log=False, nextitem=boundary)
    event("reports:" + "/".join(r.outcome[0] for r in reports))
    event(f"count={item.session.testsfailed},stop={int(bool(item.session.shouldfail))}")
    if MODE in ("shared", "local"):
        reports = runtestprotocol(item, log=False, nextitem=nextitem)
        event("reports:" + "/".join(r.outcome[0] for r in reports))
    for r in reports:
        hook.pytest_runtest_logreport(report=r)
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    return True
"""

RUN = """
import json, sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["-q", "-x", "--junitxml=out.xml", *sys.argv[2:]]))
"""


def observe(mode):
    with tempfile.TemporaryDirectory() as work:
        wd = Path(work)
        script = PRELUDE + f"MODE = {mode!r}\n" + PROBE
        (wd / "conftest.py").write_text(script)
        (wd / "test_a.py").write_text(PRELUDE + TESTS[mode])
        files = ["test_a.py"]
        if mode in ("first", "next"):
            (wd / "test_b.py").write_text(PRELUDE + "\ndef test_other(): event('other')\n")
            files.append("test_b.py")
        paths = [os.path.abspath(p) for p in sys.path]
        result = subprocess.run([sys.executable, "-BS", "-c", RUN, json.dumps(paths), *files],
                                cwd=wd, capture_output=True, text=True, timeout=30,
                                env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
        assert result.returncode in (0, 1), (result.stdout, result.stderr)
        events = (wd / "events").read_text().splitlines()
        cases = list(ET.parse(wd / "out.xml").iter("testcase"))
        outcomes = [",".join(child.tag for child in e) or "pass" for e in cases]
        if mode == "first":
            assert "previous item was not torn down properly" in result.stdout
        if mode == "xpass":
            assert "XPASS(strict)" in result.stdout
        return result.returncode, events, outcomes


def main():
    clean = "count=0,stop=0"
    success = ["reports:p/p/p", clean]
    interact = "interact=TestReport"
    error = ["in-stack=1", interact, "reports:f/p"]
    failed = ["reports:p/f/p", clean]
    throws = "call:exc=1,xfail=0"
    expected = {
        "first": (1, [*success, "in-stack=0", interact], ["pass", "error"]),
        "next": (0, [*success, "other"], ["pass", "pass"]),
        "shared": (1, ["body", *error, clean, *error], ["error"]),
        "local": (1, ["body", *error, clean, "body", *error], ["error"]),
        "sub": (1, [throws, "sub=failed", "interact=SubtestReport", throws,
                    interact, "reports:p/f/p", "count=1,stop=1"], ["failure,failure"]),
        "plain": (1, [throws, interact, *failed], ["failure"]),
        "xpass": (1, ["call:exc=0,xfail=0", *failed], ["failure"]),
    }
    for mode in TESTS:
        seen = observe(mode)
        print(mode, seen)
        assert seen == expected[mode], (mode, seen, expected[mode])


if __name__ == "__main__":
    main()
