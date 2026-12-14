"""Observe when pytest turns a failed subtest into a failed parent report.

Separately check whether the checked-in JUnit XSD actually forces two testcase
nodes on a double failure. The alternative XML shape is only a schema witness.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from lxml import etree


HOOKS = """
from pathlib import Path
import pytest
from _pytest.runner import runtestprotocol
from _pytest.subtests import failed_subtests_key


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    if item.name != "test_subtest":
        return None
    hook = item.ihook
    hook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    reports = runtestprotocol(item, log=False, nextitem=nextitem)
    parent = next(r for r in reports if r.when == "call")
    failures = item.config.stash[failed_subtests_key]
    observed = [parent.outcome, str(failures[item.id]), str(item.session.testsfailed)]
    if MODE == "reset":
        failures[item.id] = 0
    for rep in reports:
        hook.pytest_runtest_logreport(report=rep)
    observed.append(parent.outcome)
    hook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)
    Path("observation").write_text(" ".join(observed))
    return True
"""


DOUBLE = """
import pytest


@pytest.fixture
def f():
    yield
    raise RuntimeError("cleanup failed")


def test_double(f):
    assert False, "body failed"
"""
NESTED = """
def test_subtest(subtests):
    with subtests.test(msg="isolated"):
        assert False
"""
DRIVER = """
import json, sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["--junitxml=out.xml", "-o", "junit_family=xunit2",
                      "test_case.py", *sys.argv[2:]]))
"""


def verify(schema, mode):
    with tempfile.TemporaryDirectory() as work:
        wd = Path(work)
        (wd / "conftest.py").write_text(f"MODE={mode!r}\n" + HOOKS)
        (wd / "test_case.py").write_text(DOUBLE if mode == "double" else NESTED)
        args = ["-p", "no:terminal"] if mode == "no-terminal" else ["-q"]
        proc = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER,
             json.dumps([os.path.abspath(p) for p in sys.path]), *args],
            cwd=wd, text=True, capture_output=True, timeout=30,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        assert proc.returncode == 1, (proc.stdout, proc.stderr)
        xml = etree.parse(str(wd / "out.xml"), etree.XMLParser(no_network=True))
        suite = xml.find("testsuite")
        if mode != "double":
            observation = (wd / "observation").read_text()
            print(mode, observation)
            return observation
        assert schema.validate(xml)
        assert tuple(suite.get(k) for k in ("tests", "failures", "errors")) == ("2", "1", "1")
        first, second = suite.findall("testcase")
        assert first.get("name") == second.get("name") == "test_double"
        assert [c.tag for c in first] == ["failure"] and [c.tag for c in second] == ["error"]

        # Preserve both diagnostics; this is not output from a proposed implementation.
        alternative = deepcopy(xml)
        node = alternative.find("testsuite")
        first, second = node.findall("testcase")
        first.append(second.find("error"))
        node.remove(second)
        node.set("tests", "1")
        assert len(node.findall("testcase")) == 1
        assert [c.tag for c in first] == ["failure", "error"]
        assert schema.validate(alternative)
        print("double: split and combined both satisfy junit-10.xsd")
        return "valid"


if __name__ == "__main__":
    file = Path(sys.argv[1]) / "testing/example_scripts/junit-10.xsd"
    xsd = etree.XMLSchema(etree.parse(str(file), etree.XMLParser(no_network=True)))
    assert verify(xsd, "double") == "valid"
    assert verify(xsd, "normal") == "passed 1 1 failed"
    assert verify(xsd, "reset") == "passed 1 1 passed"
    assert verify(xsd, "no-terminal") == "passed 1 1 passed"
