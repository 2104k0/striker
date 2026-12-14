"""Exercise protocol boundaries of the pinned pytest, not a proposed retry implementation.

Usage: run with that pytest importable and automatic third-party plugins disabled.
Each case gets its own process, a temporary test file, a real main loop and XML.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET


TEST = """
from itertools import count
from pathlib import Path
import pytest

counter = count(1)


def event(value):
    with Path("events").open("a", encoding="utf-8") as stream:
        print(value, file=stream)


@pytest.fixture(scope="session")
def s():
    event("S+")
    yield
    event("S-")
    if LATE:
        raise RuntimeError("late finalizer")


@pytest.fixture(scope="module")
def m(s):
    event("M+")
    yield
    event("M-")


@pytest.fixture()
def f(m):
    token = next(counter)
    event(f"F+{token}")
    yield token
    event(f"F-{token}")
    if DOUBLE:
        raise RuntimeError("fixture teardown")


def test_one(f):
    event(f"call{f}")
    assert not (f == 1 or LATE), "call failure"
"""

# Only the boundaries under test. This omits policy, history and UI by design.
PLUGIN = """
from _pytest.runner import runtestprotocol
import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    boundary = {"self": item, "real": nextitem}.get(POLICY, item.parent)
    reports = runtestprotocol(item, log=(POLICY == "early"), nextitem=boundary)
    assert [rep.outcome for rep in reports] == ["passed", "failed", "passed"]
    if not (item.session.shouldfail or item.session.shouldstop):
        reports = runtestprotocol(item, log=(POLICY != "late"), nextitem=nextitem)
        if POLICY == "late":
            for rep in reports:
                hook.pytest_runtest_logreport(report=rep)
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    return True
"""

DRIVER = """
import json, sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
try:
    code = pytest.main(["-q", "-x", "--junitxml=out.xml", "test_case.py"])
except RuntimeError as exc:
    # sessionfinish is outside the normal teardown report.
    if str(exc) != "late finalizer":
        raise
    print("escaped:", exc)
    sys.exit(66)  # local sentinel, not a pytest exit status
sys.exit(code)
"""


def probe(policy):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        content = f"DOUBLE = {policy == 'double'}\nLATE = {policy == 'late'}\n" + TEST
        if policy == "late":
            content += "\ndef test_next(m):\n    event('next')\n"
        (root / "test_case.py").write_text(content, encoding="utf-8")
        if policy != "double":
            (root / "conftest.py").write_text(
                f"POLICY = {policy!r}\n" + PLUGIN, encoding="utf-8"
            )
        paths = [os.path.abspath(p) for p in sys.path]
        result = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER, json.dumps(paths)],
            cwd=root,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
            capture_output=True,
            text=True,
            timeout=30,
        )
        trace = root / "events"
        if not trace.exists() or result.returncode not in (0, 1, 66):
            raise AssertionError((policy, result.stdout, result.stderr))
        events = " ".join(trace.read_text().splitlines())
        xml = root / "out.xml"
        tags = []
        if xml.exists():
            for case in ET.parse(xml).iter("testcase"):
                tags.append(",".join(child.tag for child in case) or "pass")
        if policy == "self":
            assert "KeyError: 'f'" in result.stdout, result.stdout
        if result.returncode == 66:
            assert "escaped: late finalizer" in result.stdout
            assert "late finalizer" not in xml.read_text(encoding="utf-8")
        return events, result.returncode, tags


def main():
    s, e = "S+ M+ ", " M- S-"
    a, b = "F+1 call1 F-1", "F+2 call2 F-2"
    cases = {
        "self": (s + a + e, 1, ["failure"]),
        "real": (s + a + e + " " + s + b + e, 0, ["pass"]),
        "parent": (s + a + " " + b + e, 0, ["pass"]),
        "early": (s + a + e, 1, ["failure"]),
        "late": (s + a + " " + b + e, 66, ["failure"]),
        "double": (s + a + e, 1, ["failure", "error"]),
    }
    for policy, expected in cases.items():
        seen = probe(policy)
        print(policy, *seen)
        assert seen == expected, (policy, seen, expected)


if __name__ == "__main__":
    main()
