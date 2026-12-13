"""What does reusing a run_id guarantee? Exercise pinned Open WebUI functions.

No actual HTTP, database, Redis or generation. Two independent Python namespaces
model two workers. The asynchronous registration barrier is a controlled interleaving,
not evidence that the full HTTP endpoint accepts duplicate messages.
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path

from snapshot_probe import excerpt


def worker(repo):
    code = excerpt(repo / "backend/open_webui/runs.py",
                   "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 92, 201)
    scope = dict(asyncio=asyncio, Redis=Store, REDIS_RUNS_KEY="runs", REDIS_TASK_TTL=300,
                 REDIS_ITEM_RUNS_KEY="items", REDIS_RESPONSE_STREAMS_KEY="streams",
                 runs={}, item_runs={}, response_streams={})
    exec(compile(code, "runs.py", "exec"), scope)
    return scope


class Store:
    def __init__(self):
        self.items, self.keys, self.hashes = set(), {}, {"runs": {}, "streams": {}}
        self.saves = asyncio.Queue()
        self.release = asyncio.Event()
        self.removals = asyncio.Queue()

    def pipeline(self, *, transaction):
        assert not transaction
        return Batch(self)

    async def smembers(self, key):
        assert key == "items:C"
        return self.items.copy()


class Batch:
    def __init__(self, store):
        self.store = store
        self.actions = []
        self.saving = self.removing = False

    def set(self, key, value, ex):
        assert key == "runs:R" and ex == 300
        self.saving = True
        self.actions.append(lambda: self.store.keys.update({key: value}))

    def hset(self, key, field, value):
        self.actions.append(lambda: self.store.hashes[key].update({field: value}))

    def sadd(self, key, member):
        assert key == "items:C"
        self.actions.append(lambda: self.store.items.add(member))

    def exists(self, key):
        self.actions.append(lambda: key in self.store.keys)

    def delete(self, key):
        self.actions.append(lambda: self.store.keys.pop(key, None))

    def hdel(self, key, field):
        self.actions.append(lambda: self.store.hashes[key].pop(field, None))

    def srem(self, key, member):
        assert key == "items:C"
        self.removing = True
        self.actions.append(lambda: self.store.items.discard(member))

    async def execute(self):
        if self.saving:
            self.store.saves.put_nowait(1)
            await self.store.release.wait()
        replies = [action() for action in self.actions]
        if self.removing:
            self.store.removals.put_nowait(1)
        return replies


async def run(repo):
    a, b = worker(repo), worker(repo)
    store = Store()
    started = asyncio.Queue()
    finish_a, finish_b = asyncio.Event(), asyncio.Event()

    async def job(name, gate):
        started.put_nowait(name)
        await gate.wait()

    async def enter(scope, name, end):
        submitted = asyncio.create_task(scope["create_run"](store, job(name, end), id="C", run_id="R"))
        await store.saves.get()
        assert await started.get() == name
        assert not submitted.done()
        return submitted

    first = await enter(a, "A", finish_a)
    lookup = b["list_run_ids_by_item_id"]
    assert await lookup(store, "C") == []
    print("A started; B sees [] before registration")
    # Model the proposed retry predicate 'not listed => start the same ID'.
    second = await enter(b, "B", finish_b)
    store.release.set()
    (_, task_a), (_, task_b) = await asyncio.gather(first, second)
    assert not task_a.done() and not task_b.done() and await lookup(store, "C") == ["R"]
    print("A and B started; one ID R after both registrations")
    finish_a.set()
    await task_a
    await store.removals.get()
    assert not task_b.done() and await lookup(store, "C") == []
    print("A completed; B still running but not listed")
    finish_b.set()
    await task_b
    await store.removals.get()


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(asyncio.wait_for(run(parser.parse_args().checkout), timeout=5))
