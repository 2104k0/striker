"""Compile the proposed R4 type boundary in a disposable copy of ripgrep.

No user checkout writes. Requires Rust, Cargo and dependencies cached offline.
This exercises both current call sites, not a new multithreaded implementation.
"""
from pathlib import Path
import subprocess
import sys
import tempfile

PIN = "3e85c6c148fdce38a99ceeb9d2780dc7b03b4a4f"


def snapshot(root, scratch):
    head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True)
    assert head.strip() == PIN
    assert not subprocess.check_output(["git", "--no-optional-locks", "-C", str(root), "status", "--porcelain"])
    # Keep the original checkout and its Cargo target directory untouched.
    copy = scratch / "source"
    copy.mkdir()
    # Use committed blobs, not the working tree or ignored local Cargo config.
    # Skip upstream's HomebrewFormula symlink: the build does not require it.
    git = ["git", "--no-replace-objects", "-C", str(root)]
    entries = subprocess.check_output(git + ["ls-tree", "-rz", PIN])
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, name = entry.split(b"\t", 1)
        mode, kind, oid = meta.decode("ascii").split()
        if mode == "120000" and name == b"HomebrewFormula":
            continue
        if kind != "blob" or mode not in {"100644", "100755"}:
            raise ValueError("unexpected tracked object")
        target_file = copy / name.decode()
        if not target_file.resolve().is_relative_to(copy):
            raise ValueError("unexpected path")
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_bytes(subprocess.check_output(git + ["cat-file", "blob", oid]))
        if mode == "100755":
            target_file.chmod(0o755)
    return copy


def run(root, scratch):
    copy = snapshot(root, scratch)
    target = scratch / "target"
    cmd = ["cargo", "check", "--locked", "--offline", "--bin", "rg",
           "--jobs", "2", "--target-dir", str(target)]

    def check():
        return subprocess.run(cmd, cwd=copy, capture_output=True, text=True, timeout=300)

    def replace(path, before, after, count):
        text = path.read_text()
        assert not path.is_symlink() and path.resolve().is_relative_to(copy)
        assert text.count(before) == count
        path.write_text(text.replace(before, after))

    baseline = check()
    assert baseline.returncode == 0, baseline.stderr
    print("unmodified: OK")
    main = copy / "crates/core/main.rs"
    statement = "let haystacks = args.sort(unsorted);"
    replace(main, statement, statement + """
    fn require_send<T: Send>(_: &T) {}
    require_send(&haystacks);""", 2)
    before = check()
    assert before.returncode != 0 and before.stderr.count("error[E0277]") == 2, before.stderr
    print("original signature: E0277 at", before.stderr.count("error[E0277]"), "sites")
    signature = copy / "crates/core/flags/hiargs.rs"
    old = "Iterator<Item = Haystack> + 'a"
    replace(signature, old, "Iterator<Item = Haystack> + Send + 'a", 2)
    after = check()
    assert after.returncode == 0, after.stderr
    print("return + input Send: OK")


if __name__ == "__main__":
    repo = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory() as name:
        run(repo, Path(name))
