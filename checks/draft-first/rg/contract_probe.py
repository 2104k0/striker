"""Linux contract test for the *unmodified* ripgrep checkout (not a speed test)."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def run(binary, cwd):
    def invoke(threads, *flags, sink=subprocess.PIPE):
        args = [str(binary), "--no-config", "--sort", "path", f"-j{threads}", *flags,
                "hit", "second", "first", "first/a+"]
        result = subprocess.run(args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=sink,
                                stderr=subprocess.PIPE, timeout=10,
                                env={"HOME": str(cwd), "LC_ALL": "C"})
        assert not result.stderr, result.stderr
        return result

    # Argument order, component ordering, one miss, one repeated input.
    for path in ("first/a/b", "first/a+", "first/none", "second/y"):
        file = cwd / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(b"absent\n" if file.name == "none" else b"hit\n")
    expected = ["second/y", "first/a/b", "first/a+", "first/a+"]
    heading = "\n\n".join(f"{p}\nhit" for p in expected) + "\n"

    def json_search(n, quiet):
        result = invoke(n, "--json", *(["--quiet"] if quiet else []))
        assert result.returncode == 0
        events = [json.loads(line) for line in result.stdout.splitlines()]
        expected_types = ([] if quiet else ["begin", "match", "end"] * 4) + ["summary"]
        assert [x["type"] for x in events] == expected_types
        paths = [x["data"]["path"]["text"] for x in events if x["type"] == "begin"]
        assert paths == ([] if quiet else expected)
        stats = events[-1]["data"]["stats"]
        assert (stats["matches"], stats["searches"], stats["searches_with_match"]) == (4, 5, 4)
        assert stats["bytes_searched"] == 23 and (stats["bytes_printed"] == 0) == quiet
        for event in events:
            if event["type"] in ("summary", "end"):
                del event["data"]["stats"]["elapsed"]
        del events[-1]["data"]["elapsed_total"]
        return events

    for n in (1, 4):
        result = invoke(n, "--heading", "--color=never")
        assert result.returncode == 0 and result.stdout == heading.encode()
    for quiet in (False, True):
        assert json_search(1, quiet) == json_search(4, quiet)
    print("order:", expected, "files searched: 5, matches: 4, quiet JSON: summary only")

    # No reader exists even when the child starts: unlike 'head', this has no
    # scheduling race. These statuses are for this exact input and build.
    for mode, expected_code in (("--line-buffered", 1), ("--block-buffered", 0), ("--quiet", 0)):
        read_end, write_end = os.pipe()
        os.close(read_end)
        try:
            codes = [invoke(n, mode, sink=write_end).returncode for n in (1, 4)]
        finally:
            os.close(write_end)
        assert codes == [expected_code] * 2
        print("closed pipe", mode, "exit", expected_code)


def before_eof(binary, cwd):
    """The producer waits for the match before sending EOF. No sleeps."""
    from selectors import DefaultSelector, EVENT_READ
    from time import monotonic

    prefix = [str(binary), "--no-config", "--sort", "path", "--line-buffered"]
    for threads in ("-j1", "-j4"):
        for machine in (False, True):
            args = prefix + [threads] + (["--json"] if machine else [])
            # Two explicit inputs: the search is not a single-file shortcut.
            args += ["hit", "-", "first/none"]
            with subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env={"HOME": str(cwd), "LC_ALL": "C"}) as proc:
                try:
                    proc.stdin.write(b"hit\n")
                    proc.stdin.flush()
                    # Keep stdin open until the user can see the first match.
                    seen = b""
                    expires = monotonic() + 5.0
                    with DefaultSelector() as selector:
                        selector.register(proc.stdout, EVENT_READ)
                        while True:
                            if not selector.select(max(0, expires - monotonic())):
                                raise TimeoutError("No match before EOF")
                            chunk = os.read(proc.stdout.fileno(), 4096)
                            assert chunk, "stdout closed before first match"
                            seen += chunk
                            if not machine and seen.endswith(b":hit\n"):
                                break
                            if machine and any(json.loads(line)["type"] == "match"
                                               for line in seen.split(b"\n")[:-1]):
                                break
                    rest, errors = proc.communicate(timeout=5)
                    assert not errors and proc.returncode == 0
                    if machine:
                        types = [json.loads(line)["type"] for line in (seen + rest).splitlines()]
                        assert types == ["begin", "match", "end", "summary"], types
                    else:
                        assert (seen + rest).endswith(b":hit\n")
                    print(threads, "JSON" if machine else "text", "match before stdin EOF")
                finally:
                    if proc.poll() is None:
                        proc.kill()

        # No input (not even EOF) will be sent on the second path.
        # The existing quiet search exits on the first input. A speculative
        # worker stuck reading stdin cannot be stopped by a flag alone.
        args = prefix + [threads, "--quiet", "hit", "second/y", "-"]
        with subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env={"HOME": str(cwd), "LC_ALL": "C"}) as proc:
            try:
                code = proc.wait(timeout=5)
                assert code == 0, code
                assert not proc.stdout.read() and not proc.stderr.read()
                print(threads, "quiet exits before second input supplies any data")
            finally:
                if proc.poll() is None:
                    proc.kill()


def separator_stats(binary, cwd):
    # Same displayed payload length whichever of the two files finishes first.
    import re
    for name in ("left", "right"):
        (cwd / name).write_bytes(b"hit\n")

    def get(*settings):
        result = subprocess.run(
            [str(binary), "--no-config", "--color=never", "--heading", "--stats",
             *settings, "hit", "left", "right"],
            cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
            env={"HOME": str(cwd), "LC_ALL": "C"}, check=True,
        )
        assert not result.stderr
        sides = (b"left\nhit\n", b"right\nhit\n")
        payload = next(b"\n".join(order) for order in (sides, sides[::-1])
                       if result.stdout.startswith(b"\n".join(order)))
        stats = result.stdout[len(payload):]
        total = re.search(rb"(?m)^(\d+) bytes printed$", stats)
        assert total, result.stdout
        return len(payload), int(total[1])

    original = get("--sort", "path", "-j1")
    requested = get("--sort", "path", "-j4")
    parallel = get("-j4")
    print("heading bytes / reported bytes:", original, requested, parallel)
    assert requested == original == (20, 20)
    assert parallel == (20, 19)


def terminator_stats(binary, cwd):
    """The ordered printer uses its line terminator even for file separators."""
    import re
    cases = (("--crlf", b"\r\n"), ("--null-data", b"\0"))
    for flag, end in cases:
        for name in ("left", "right", "gap"):
            (cwd / name).write_bytes((b"miss" if name == "gap" else b"hit") + end)
        sides = (b"left" + end + b"hit" + end, b"right" + end + b"hit" + end)
        for threads, ordered in (("-j1", True), ("-j4", True), ("-j4", False)):
            args = ["--sort", "path"] if ordered else []
            result = subprocess.run(
                [str(binary), "--no-config", "--color=never", "--heading", "--stats",
                 flag, threads, *args, "hit", "left", "gap", "right"],
                cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
                env={"HOME": str(cwd), "LC_ALL": "C"}, check=True,
            )
            assert not result.stderr
            data = result.stdout
            sep = end if ordered else b"\n"
            choices = (sides,) if ordered else (sides, sides[::-1])
            matches = [sep.join(order) for order in choices if data.startswith(sep.join(order))]
            assert len(matches) == 1, data
            count = re.search(rb"(?m)^(\d+) bytes printed$", data[len(matches[0]):])
            assert count, data
            n = int(count[1])
            expected = len(end.join(sides))
            print(flag, threads, "ordered" if ordered else "unsorted",
                  "separator", repr(sep), "length", len(matches[0]), "stats", n)
            if ordered:
                assert n == expected
            else:
                assert n == sum(map(len, sides)) and sep != end
                assert (n + 1 == expected) == (end == b"\0")


def reverse_oracle(binary, cwd):
    """R3 section 7.1: Path::cmp is not the order of raw path strings."""
    (cwd / "a").mkdir()
    for name in ("a/b", "a+", "a.txt"):
        (cwd / name).write_bytes(b"foo\n")
    for flag, expected in (
        ("--sort", ["a/b", "a+", "a.txt"]),
        ("--sortr", ["a.txt", "a+", "a/b"]),
    ):
        data, raw = [], []
        for n in (1, 2, 4, 8):
            result = subprocess.run(
                [str(binary), "--no-config", flag, "path", f"-j{n}", "--json", "foo"],
                cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
                env={"HOME": str(cwd), "LC_ALL": "C"}, check=True,
            )
            assert not result.stderr
            raw.append(result.stdout)
            events = [json.loads(line) for line in result.stdout.splitlines()]
            assert [e["type"] for e in events] == ["begin", "match", "end"] * 3 + ["summary"]
            paths = [e["data"]["path"]["text"] for e in events if e["type"] == "begin"]
            assert paths == expected, paths
            for event in events:
                if event["type"] in ("summary", "end"):
                    del event["data"]["stats"]["elapsed"]
            del events[-1]["data"]["elapsed_total"]
            data.append(events)
        assert all(row == data[0] for row in data), data
        # Elapsed times can differ even before introducing any parallelism.
        print(flag, expected, "raw variants", len(set(raw)), "normalized variants", 1)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    exe = parser.parse_args().binary.resolve(strict=True)
    version = subprocess.check_output([str(exe), "--version"], timeout=10).splitlines()[0]
    assert b"3e85c6c148" in version, "Build ripgrep from the pinned checkout"
    print(version.decode())
    with TemporaryDirectory() as work:
        run(exe, Path(work))
        before_eof(exe, Path(work))
        separator_stats(exe, Path(work))
        terminator_stats(exe, Path(work))
    with TemporaryDirectory() as work:
        reverse_oracle(exe, Path(work))
