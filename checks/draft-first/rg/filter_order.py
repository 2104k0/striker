"""Additional, post-answer Linux probe for N3: compare two buffering modes."""
from pathlib import Path
import subprocess
import sys
import tempfile

from prefix_probe import FILTER


def run(binary, cwd):
    pre = cwd / "filter"
    pre.write_text(FILTER, encoding="ascii")
    pre.chmod(0o700)
    (cwd / "broken").write_bytes(b"hit\n")
    for n in (1, 4):
        for flag in ("--line-buffered", "--block-buffered"):
            result = subprocess.run(
                [str(binary), "--no-config", "--sort", "path", f"-j{n}", flag,
                 "--json", "--pre", str(pre), "hit", "broken"],
                cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, timeout=10, env={"HOME": str(cwd), "LC_ALL": "C"},
            )
            assert result.returncode == 2
            data = result.stdout
            kinds = (b"begin", b"match", b"end", b"summary")
            marks = {name: b'"type":"' + name + b'"' for name in kinds}
            marks[b"failure"] = b"fixture_failure"
            for label, key in marks.items():
                assert data.count(key) == int(label != b"end"), data
            observed = sorted((name for name in marks if name != b"end"),
                              key=lambda name: data.index(marks[name]))
            expected = [b"begin", b"match", b"summary"]
            expected.insert(2 if flag == "--line-buffered" else 0, b"failure")
            assert observed == expected, data
            print(n, flag, *(name.decode("ascii") for name in observed))


if __name__ == "__main__":
    exe = Path(sys.argv[1]).resolve(strict=True)
    assert b"3e85c6c148" in subprocess.check_output([str(exe), "--version"], timeout=10)
    with tempfile.TemporaryDirectory() as folder:
        run(exe, Path(folder))
