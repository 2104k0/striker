"""Check the two-module acceptance example and state ownership from pytest R1.

These are targeted observations of pytest itself, not an implementation of
the proposed retry switch. Two calls are hard-coded where the input is known.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET

import pytest


CONFT = """
from pathlib import Path
import pytest
from _pytest.runner import runtestprotocol


def log(value):
    with Path("events").open("a") as f:
        print(value, file=f)


@pytest.fixture(scope="module")
def mod():
    log("M+")
    yield
    log("M-")


@pytest.fixture
def fn(mod):
    log("F+")
    yield
    log("F-")


def pytest_collection_modifyitems(items):
    items[0].user_properties.append(("suite", "seeded"))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    rep = yield
    if rep.when == "call" and item.name == "test_alpha":
        exc = type(call.excinfo.value).__name__ if call.excinfo else "-"
        log((exc, rep.outcome, list(rep.user_properties)))
    return rep


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    if item.name != "test_alpha":
        return None
    assert nextitem is not None and nextitem.parent != item.parent
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    if MODE != "exit":
        # First attempt is known to fail, second to succeed.
        initial = item.user_properties[:]
        for first in (True, False):
            item.user_properties[:] = [] if MODE == "clear" else initial
            boundary = item.parent if first and MODE != "real" else nextitem
            reports = runtestprotocol(item, log=False, nextitem=boundary)
    else:
        reports = runtestprotocol(item, log=False, nextitem=nextitem)
    for rep in reports:
        hook.pytest_runtest_logreport(report=rep)
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    return True
"""

TEST = """
count = 0

def test_alpha(fn, request):
    global count
    count += 1
    request.node.user_properties.append(("attempt", count))
    assert count == 2
"""

DRIVER = """
import json, sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["-q", "--junitxml=out.xml", "test_a.py", "test_b.py"]))
"""


def trial(mode):
    with tempfile.TemporaryDirectory() as work:
        p = Path(work)
        (p / "conftest.py").write_text(f"MODE = {mode!r}\n" + CONFT)
        (p / "test_a.py").write_text("def test_alpha(): raise SystemExit(7)" if mode == "exit" else TEST)
        (p / "test_b.py").write_text("def test_beta(): pass")
        result = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER,
             json.dumps([os.path.abspath(x) for x in sys.path])],
            cwd=work, capture_output=True, text=True, timeout=30,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        expected = int(mode == "exit")
        assert result.returncode == expected, (result.stdout, result.stderr)
        events = (p / "events").read_text().splitlines()
        suite = ET.parse(p / "out.xml").find("testsuite")
        assert (suite.get("tests"), suite.get("failures")) == ("2", str(expected))
        cases = list(suite.iter("testcase"))
        assert [c.get("name") for c in cases] == ["test_alpha", "test_beta"]
        attrs = [(a.get("name"), a.get("value")) for a in cases[0].iter("property")]
        print(mode, " ".join(events), "XML", attrs)
        return events, attrs


def main():
    st = pytest.Stash()
    key = pytest.StashKey[bool]()
    st[key] = True
    try:
        st.pop(key, False)
    except AttributeError as exc:
        print(exc)
    else:
        raise AssertionError("Unexpected Stash API")
    value = st.get(key, False)
    del st[key]
    assert value and key not in st

    seed = [("suite", "seeded")]
    for mode in ("parent", "real", "clear"):
        before = [] if mode == "clear" else seed
        one = str(("AssertionError", "failed", before + [("attempt", 1)]))
        two = str(("-", "passed", before + [("attempt", 2)]))
        extra = ["M-", "M+"] if mode == "real" else []
        order = ["M+", "F+", one, "F-", *extra, "F+", two, "F-", "M-"]
        assert trial(mode) == (order, before + [("attempt", "2")])
    assert trial("exit") == ([str(("SystemExit", "failed", seed))], seed)


if __name__ == "__main__":
    main()
