"""Falsify or check proposed publication schedules, not a feature of HTTPX today.

Use real renames in private temporary directories. Do not model power loss,
durability, concurrent locks, clean-up, or the safety of a production store.
"""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def replace(path, data):
    temporary = path.with_suffix(".pending")
    with temporary.open("xb") as stream:
        stream.write(data)
    os.replace(temporary, path)


def publish(index, etag, body):
    replace(index, json.dumps({"etag": etag, "path": body.name,
                               "body_size": body.stat().st_size}).encode())


def read(index):
    meta = json.loads(index.read_bytes())
    data = (index.parent / meta["path"]).read_bytes()
    if meta["body_size"] != len(data):
        return None
    return meta["etag"], data


def same_name(root):
    # First generation was complete, then a different response of the same
    # size arrived for the same variant. Writer stops after its first rename.
    body, index = root / "body-one", root / "meta-one.json"
    replace(body, b"AB")
    publish(index, "v1", body)
    assert read(index) == ("v1", b"AB")
    replace(body, b"CD")
    mixed = read(index)
    print("Fixed name, size check:", mixed)
    assert mixed == ("v1", b"CD")


def new_name(root):
    old, new, index = root / "g1", root / "g2", root / "current.json"
    replace(old, b"AB")
    publish(index, "v1", old)
    expected = index.read_bytes()
    replace(new, b"CD")
    first = read(index)
    assert first == ("v1", b"AB")
    publish(index, "v2", new)
    second = read(index)
    assert second == ("v2", b"CD")
    print("New generations, before and after the index switch:", first, second)

    # A conditional request started on v1. Its valid 304 returns only after
    # v2 was installed. An unconditional refresh can undo the newer 200.
    # Demonstrate the two outcomes at a simulated serialized commit point.
    current = index.read_bytes()
    refreshed = json.dumps({**json.loads(expected), "refreshed": True}).encode()
    replace(index, refreshed)
    reverted = read(index)
    assert reverted == ("v1", b"AB")
    replace(index, current)

    def guarded_refresh(original, updated):
        # Caller must hold a writer lock across BOTH comparison and replace,
        # or use transactional compare-and-swap. No concurrent writers here.
        if index.read_bytes() != original:
            return False
        replace(index, updated)
        return True

    accepted = guarded_refresh(expected, refreshed)
    protected = read(index)
    assert not accepted and protected == ("v2", b"CD")
    accepted = guarded_refresh(current, json.dumps({**json.loads(current), "refreshed": True}).encode())
    assert accepted and json.loads(index.read_bytes())["refreshed"] and read(index) == protected
    print("Late 304, unconditional republish vs generation check:", reverted, protected)


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        same_name(Path(work))
        new_name(Path(work))
