"""Extra Linux compatibility probes for unmodified 3e85c6c. Not a speed test.

Supply the trusted binary built from the pinned source, not an installed rg.
Uses /usr/bin/python3 as a local --pre helper in an executable temporary folder.
"""
from argparse import ArgumentParser
from base64 import b64decode
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


FILTER = """#!/usr/bin/python3
import sys

path = sys.argv[1]
with open("trace", "a", encoding="utf-8") as log:
    log.write(path + "\\n")
print("hit", flush=True)
if path == "broken":
    print("fixture_failure", file=sys.stderr)
    sys.exit(7)
"""


def run(binary, cwd, threads):
    def invoke(paths, *options, status=0, visits=()):
        trace = cwd / "trace"
        trace.write_bytes(b"")
        command = [str(binary), "--no-config", "--sort", "path", "-j", str(threads), *options, "hit", *paths]
        result = subprocess.run(command, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=10, env={"HOME": str(cwd), "LC_ALL": "C"})
        assert result.returncode == status, result
        assert trace.read_bytes().splitlines() == [p.encode() for p in visits]
        return result

    def events(result, expected, counts):
        output = [json.loads(line) for line in result.stdout.splitlines()]
        assert [e["type"] for e in output] == expected + ["summary"], output
        stats = output[-1]["data"]["stats"]
        assert (stats["searches"], stats["matches"]) == counts, stats
        return output[:-1]

    for name in ("first", "second", "broken"):
        (cwd / name).write_bytes(b"hit\n")
    pre = cwd / "filter"
    pre.write_text(FILTER, encoding="ascii")
    pre.chmod(0o700)

    # Diagnostics must be committed in walk order, even for failures that
    # never turn into a Haystack. Quiet + JSON still visits later paths.
    assert not invoke(["first", "missing"], "--quiet").stderr
    assert b"missing" in invoke(["missing", "first"], "--quiet").stderr
    result = invoke(["first", "missing"], "--quiet", "--json")
    assert b"missing" in result.stderr
    events(result, [], (1, 1))
    result = invoke(["first", "missing"], "--no-messages", status=2)
    assert not result.stderr and result.stdout == b"first:hit\n"
    print("quiet: trailing error hidden, leading error visible; quiet JSON: trailing error visible")

    # Filtering the output of speculative commands cannot undo their effects.
    files = ["first", "second"]
    result = invoke(files, "--quiet", "--pre", str(pre), visits=files[:1])
    assert not result.stdout and not result.stderr
    result = invoke(files, "--quiet", "--json", "--pre", str(pre), visits=files)
    assert not result.stderr
    events(result, [], (2, 2))
    print("helper started: quiet 1, quiet JSON 2")

    # Failure after a visible match: no end, no file in the totals.
    for paths in (["broken"], ["broken", "second"], ["first", "broken"]):
        result = invoke(paths, "--json", "--pre", str(pre), status=2, visits=paths)
        assert b"broken" in result.stderr and b"fixture_failure" in result.stderr
        expected = [(name, kind) for name in paths
                    for kind in (["begin", "match"] if name == "broken" else ["begin", "match", "end"])]
        seen = events(result, [kind for name, kind in expected], (len(paths) - 1, len(paths) - 1))
        assert [e["data"]["path"]["text"] for e in seen] == [name for name, kind in expected]
        if len(paths) == 1:
            summary = json.loads(result.stdout.splitlines()[-1])
            assert summary["data"]["stats"]["bytes_printed"] == 0
    print("failed --pre: begin, match, no end; exit 2; excludes failed file from summary")

    # Same path string but different search policy for explicit vs walked entries.
    (cwd / "bin").mkdir(exist_ok=True)
    (cwd / "bin/x").write_bytes(b"\0hit\n")
    triple = ["begin", "match", "end"]
    events(invoke(["bin"], "--json", status=1), [], (1, 0))
    events(invoke(["bin/x"], "--json"), triple, (1, 1))
    events(invoke(["bin", "bin/x"], "--json"), triple, (2, 1))
    print("NUL file: walked 0, explicit 1; combined 2 searches but 1 match")

    # Lossy decoding would silently merge two names on POSIX.
    folder = cwd / "names"
    folder.mkdir(exist_ok=True)
    raw = [b"names/x-\xef\xbf\xbd", b"names/x-\xff"]
    for path in raw:
        with open(os.path.join(os.fsencode(cwd), path), "wb") as f:
            f.write(b"hit\n")
    output = events(invoke(["names"], "--json"), triple * 2, (2, 2))
    first, second = [e["data"]["path"] for e in output if e["type"] == "begin"]
    assert first["text"].encode() == raw[0] and b64decode(second["bytes"], validate=True) == raw[1]
    print("two distinct POSIX names in order: text then base64 bytes")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    exe = parser.parse_args().binary.resolve(strict=True)
    version = subprocess.check_output([str(exe), "--version"], timeout=10).splitlines()[0]
    assert b"3e85c6c148" in version, "Build ripgrep from the pinned checkout"
    print(version.decode())
    for n in (1, 4):
        print("requested threads", n)
        with TemporaryDirectory() as temporary:
            run(exe, Path(temporary), n)
