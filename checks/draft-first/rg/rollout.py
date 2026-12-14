"""Post-answer check of the *first* D3 rollout step on pinned ripgrep.

Linux, Rust, offline Cargo deps, /usr/bin/python3 and an executable temp dir.
Does not implement the new pipeline or write to the supplied checkout.
"""
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile

from send_check import snapshot


def build(root, target):
    subprocess.run(["cargo", "build", "--quiet", "--locked", "--offline", "--bin", "rg",
                    "--jobs", "2", "--target-dir", str(target)], cwd=root, check=True, timeout=300)
    return target / "debug/rg"


def enable_path_threads(root):
    hiargs = root / "crates/core/flags/hiargs.rs"
    text = hiargs.read_text()
    old = "let threads = if low.sort.is_some() || paths.is_one_file {"
    new = """let sort_forces_single = low.sort.as_ref().is_some_and(|sort| {
            !matches!(sort.kind, SortModeKind::Path) || matches!(low.mode, Mode::Files)
        });
        let threads = if sort_forces_single || paths.is_one_file {"""
    guard = 'assert_eq!(1, self.threads, "sorting implies single threaded");'
    assert text.count(old) == text.count(guard) == 1
    hiargs.write_text(text.replace(old, new).replace(guard, ""))


FILTER = """#!/usr/bin/python3
import signal
import sys
from pathlib import Path
if Path(sys.argv[1]).name == 'a':
    signal.alarm(15)
    with open('gate', 'rb', buffering=0) as f:
        if f.read(1) != b'!':
            sys.exit(71)
    signal.alarm(0)
sys.stdout.buffer.write(sys.stdin.buffer.read())
"""


def observe(exe, work, n, hold):
    # Only the filter on 'a' waits for permission. For the counterexample
    # release it after a full line is already visible on the stdout pipe.
    fd = os.open(work / "gate", os.O_RDWR | os.O_NONBLOCK)
    try:
        if not hold:
            os.write(fd, b"!")
        with subprocess.Popen(
            [str(exe), "--no-config", "--sort", "path", f"-j{n}", "--line-buffered",
             "--pre", str(work / "filter"), "hit", "a", "b"],
            cwd=work, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={"LC_ALL": "C", "HOME": str(work)}, bufsize=0,
        ) as child:
            first = b""
            if hold:
                if select.select([child.stdout], [], [], 10)[0]:
                    first = child.stdout.readline()
                os.write(fd, b"!")
            rest, err = child.communicate(timeout=20)
            assert not err and child.returncode == 0, (err, child.returncode)
            out = first + rest
            if hold:
                assert first == b"b:hit\n", "Did not observe b before releasing a"
            assert out == (b"b:hit\na:hit\n" if hold else b"a:hit\nb:hit\n")
            print(f"-j{n} gate={'after first output' if hold else 'open'}:", out)
    finally:
        os.close(fd)


def run(repo, work):
    source = snapshot(repo, work)
    target = work / "target"
    fixture = work / "fixture"
    fixture.mkdir()
    for name in ("a", "b"):
        (fixture / name).write_bytes(b"hit\n")
    (fixture / "filter").write_text(FILTER)
    (fixture / "filter").chmod(0o700)
    os.mkfifo(fixture / "gate", mode=0o600)
    exe = build(source, target)
    print("Original:")
    observe(exe, fixture, 1, False)
    observe(exe, fixture, 2, False)
    enable_path_threads(source)
    print("D3 intermediate state (selector unchanged):")
    exe = build(source, target)
    observe(exe, fixture, 1, False)
    observe(exe, fixture, 2, True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        run(Path(sys.argv[1]).resolve(strict=True), Path(folder))
