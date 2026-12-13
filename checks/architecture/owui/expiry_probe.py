"""Observe cleanup during a lookup in Open WebUI's hash-pinned runs.py.

Only a small, deterministic Redis command double is used. This is not a
simulation of Redis timing, transactions, network failures or task execution.
"""
from argparse import ArgumentParser
import ast
import asyncio
from hashlib import sha256
from pathlib import Path


def functions(root):
    path = root / "backend/open_webui/runs.py"
    source = path.read_bytes().replace(b"\r\n", b"\n")
    if sha256(source).hexdigest() != "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588":
        raise ValueError("Expected unmodified Open WebUI runs.py at f8e9e6c")
    names = {"redis_cleanup_run", "redis_list_runs", "list_run_ids_by_item_id",
             "get_response_streams_by_chat_id"}
    nodes = [n for n in ast.parse(source).body
             if isinstance(n, ast.AsyncFunctionDef) and n.name in names]
    if {n.name for n in nodes} != names:
        raise ValueError("Missing run functions")
    scope = dict(Redis=Probe, REDIS_TASK_TTL=300, REDIS_RUNS_KEY="tasks",
                 REDIS_ITEM_RUNS_KEY="items", REDIS_RESPONSE_STREAMS_KEY="streams")
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "runs.py", "exec"), scope)
    return scope


class Probe:
    """The direct commands and pipeline operations used by this one lookup."""

    def __init__(self, alive):
        self.items = {"items:C": {"R"}}
        self.values = {"streams:R": b"partial"}
        if alive:
            self.values["tasks:R"] = b"1"
        self.hashes = {"tasks": {"R": "C"}, "streams": {"R": b"legacy partial"}}
        self.pending = []

    async def smembers(self, key):
        return self.items[key].copy()

    def pipeline(self, *, transaction):
        if transaction or self.pending:
            raise ValueError("Unexpected pipeline shape")
        return self

    def exists(self, key):
        self.pending.append(lambda: key in self.values)

    def delete(self, key):
        self.pending.append(lambda: self.values.pop(key, None))

    def srem(self, key, member):
        self.pending.append(lambda: self.items[key].discard(member))

    def hdel(self, key, field):
        self.pending.append(lambda: self.hashes[key].pop(field, None))

    async def execute(self):
        actions, self.pending = self.pending, []
        return [action() for action in actions]


async def run(root):
    upstream = functions(root)
    alive, expired = Probe(True), Probe(False)
    ids = await upstream["list_run_ids_by_item_id"](alive, "C")
    if ids != ["R"] or alive.values.get("streams:R") != b"partial":
        raise AssertionError("Unexpected active-run control")
    print("active: listing returned R; snapshot retained")
    if expired.values.get("streams:R") != b"partial":
        raise AssertionError("Snapshot must be present before the read")
    results = await upstream["get_response_streams_by_chat_id"](expired, "C")
    if results or "streams:R" in expired.values or "R" in expired.hashes["streams"] or expired.items["items:C"]:
        raise AssertionError("Expected an empty result and removal of both snapshots and membership")
    print("expired: query returned []; current and legacy snapshots removed; membership removed")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
