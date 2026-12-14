"""What a report-only retry rule sees after pytest's xfail handling.

This is a test hook, not an implementation of retries. Each invocation runs a
single item in isolation; deliberately keep real fixtures out of this probe.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HOOKS = """
from pathlib import Path
import pytest
from _pytest.runner import runtestprotocol
from _pytest.skipping import xfailed_key

observed = []


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    rep = yield
    if rep.when == "call":
        observed.append((rep.outcome, hasattr(rep, "wasxfail"),
                         call.excinfo.typename if call.excinfo else "-",
                         item.stash.get(xfailed_key, None) is not None))
    return rep


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    reports = runtestprotocol(item, log=False, nextitem=None)
    report = next(r for r in reports if r.when == "call")
    retry = report.failed and not hasattr(report, "wasxfail")
    if MODE == "report" and retry:
        reports = runtestprotocol(item, log=False, nextitem=None)
    for rep in reports:
        hook.pytest_runtest_logreport(report=rep)
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    Path("observed").write_text(json.dumps(observed))
    return True
"""
TEST = """
import pytest

ran = False


@pytest.mark.xfail(strict=True, raises=ValueError)
def test_strict():
    global ran
    if ran:
        raise ValueError("expected on the next attempt")
    ran = True


@pytest.mark.xfail(strict=True, raises=ValueError)
def test_other_exception():
    raise RuntimeError("not an expected failure")


@pytest.mark.xfail(False, reason="not active")
def test_inactive():
    raise RuntimeError("ordinary failure")
"""
DRIVER = """
import json, sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["-q", sys.argv[2]]))
"""


def run(test, mode):
    with tempfile.TemporaryDirectory() as work:
        base = Path(work)
        (base / "conftest.py").write_text(f"import json\nMODE={mode!r}\n" + HOOKS)
        (base / "test_case.py").write_text(TEST)
        result = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER,
             json.dumps([os.path.abspath(x) for x in sys.path]), "test_case.py::test_" + test],
            cwd=work, capture_output=True, text=True, timeout=30,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        assert result.returncode in (0, 1), result.stderr
        observations = json.loads((base / "observed").read_bytes())
        print(test, mode, observations, "exit", result.returncode)
        return observations, result.returncode


if __name__ == "__main__":
    strict = ["failed", False, "-", True]
    assert run("strict", "once") == ([strict], 1)
    assert run("strict", "report") == ([strict, ["skipped", True, "ValueError", True]], 0)
    assert run("other_exception", "once") == ([["failed", False, "RuntimeError", True]], 1)
    assert run("inactive", "once") == ([["failed", False, "RuntimeError", False]], 1)
