"""Validate alternative locations for retry history with pinned pytest and its own XSD.

Run after the first control and draft. The miniature hook adds one illustrative
past failure to a real passing case and to a real failing case, without retrying.
It is not a complete design or a quality score.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from lxml import etree


REPORTER = """
from xml.etree import ElementTree as ET

import pytest
from _pytest.junitxml import xml_key


def pytest_configure(config):
    global configuration
    configuration = config


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_logreport(report):
    if report.when != "call":
        return
    reporter = configuration.stash[xml_key].node_reporter(report)
    if MODE == "property":
        reporter.add_property("pytest.retries", 1)
    elif MODE == "capture":
        report.sections.append(("Captured stdout call", "attempt 1: failure"))
    elif MODE == "explicit":
        node = ET.Element("system-out")
        node.text = "attempt 1: failure"
        reporter.append(node)
    elif MODE in ("retry", "no-type"):
        tag = "flakyFailure" if report.passed else "rerunFailure"
        node = ET.Element(tag, message="attempt 1")
        if MODE == "retry":
            node.set("type", "AssertionError")
        ET.SubElement(node, "stackTrace").text = "attempt 1: failure"
        reporter.append(node)
"""

DRIVER = """
import json,sys
sys.path[:] = json.loads(sys.argv[1])
import pytest
sys.exit(pytest.main(["-q", "-o", "junit_family=xunit2", "--junitxml=out.xml", "test_case.py"]))
"""


def examine(schema, mode):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "test_case.py").write_text("def test_ok(): pass\ndef test_bad(): assert False\n")
        (root / "conftest.py").write_text(f"MODE={mode!r}\n" + REPORTER)
        result = subprocess.run(
            [sys.executable, "-BS", "-c", DRIVER,
             json.dumps([os.path.abspath(p) for p in sys.path])],
            cwd=root, capture_output=True, text=True, timeout=30,
            env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        )
        assert result.returncode == 1, (result.stdout, result.stderr)
        xml = etree.parse(str(root / "out.xml"), etree.XMLParser(no_network=True))
        suite = xml.find("testsuite")
        counts = tuple(suite.get(k) for k in ("tests", "failures", "errors"))
        assert counts == ("2", "1", "0")
        outcomes = {t.get("name"): [c.tag for c in t] for t in suite.findall("testcase")}
        assert list(outcomes) == ["test_ok", "test_bad"] and len(suite.findall("testcase")) == 2
        valid = schema.validate(xml)
        print(mode, counts, valid, *outcomes.values())
        if mode == "property":
            assert not valid and "properties" in schema.error_log.last_error.message
        if mode == "no-type":
            assert not valid and "type" in schema.error_log.last_error.message
        return (valid, outcomes["test_ok"], outcomes["test_bad"])


def main(xsd):
    schema = etree.XMLSchema(etree.parse(str(xsd), etree.XMLParser(no_network=True)))
    controls = (True, [], ["failure"])
    retry = (["flakyFailure"], ["rerunFailure", "failure"])
    cases = {
        "ordinary": controls,
        "property": (False, ["properties"], ["properties", "failure"]),
        "capture": controls,
        "explicit": (True, ["system-out"], ["system-out", "failure"]),
        "no-type": (False, *retry),
        "retry": (True, *retry),
    }
    for mode, expected in cases.items():
        observed = examine(schema, mode)
        assert observed == expected, (mode, observed, expected)


if __name__ == "__main__":
    main(Path(sys.argv[1]) / "testing/example_scripts/junit-10.xsd")
