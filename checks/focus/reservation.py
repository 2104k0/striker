"""Two requests for the same operation: claim vs registration, isolated fixture.

Open WebUI f8e9e6c create_run, lookup and cleanup. Replace the shared registry
with a pausable in-memory double. The proposed pre-check is a separate model,
not upstream code. No live server, Redis, model, network or physical time.
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "draft-first/owui"))
from snapshot_probe import excerpt  # noqa: E402


async def trial(repo, pause_first_registration, keep_pending):
    entered, permit, finished = [asyncio.Event() for _ in range(3)]
    running = {k: asyncio.Event() for k in ("A", "B")}
    visible, starts, tasks = set(), [], []
    reservation = None
    store = object()

    async def register(redis, run_id, chat):
        assert redis is store and chat == "C"
        if run_id == "A" and pause_first_registration:
            entered.set()
            await permit.wait()
        visible.add(run_id)

    async def remove(redis, run_id, chat):
        assert redis is store and chat == "C"
        visible.remove(run_id)

    async def listed(redis, chat):
        assert redis is store and chat == "C"
        return sorted(visible)

    scope = dict(runs={}, item_runs={}, response_streams={}, asyncio=asyncio,
                 redis_save_run=register, redis_cleanup_run=remove, redis_list_runs=listed)
    code = excerpt(repo / "backend/open_webui/runs.py",
                   "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 145, 201)
    exec(compile(code, "runs.py", "exec"), scope)

    async def work(run_id):
        starts.append(run_id)
        running[run_id].set()
        await finished.wait()

    async def request(run_id):
        nonlocal reservation
        # A single claim for the same chat+message, no expiry or failed writes.
        # No await between inspecting an empty slot and reserving it.
        if reservation is not None:
            active = await scope["list_run_ids_by_item_id"](store, "C")
            if reservation in active or keep_pending:
                return reservation
            reservation = None
        reservation = run_id
        owner, task = await scope["create_run"](store, work(run_id), id="C", run_id=run_id)
        tasks.append(task)
        return owner

    first = asyncio.create_task(request("A"))
    if pause_first_registration:
        await entered.wait()
    else:
        assert await first == "A"
    await running["A"].wait()
    assert starts == ["A"] and bool(visible) == (not pause_first_registration)
    second = await request("B")
    await running[second].wait()
    permit.set()
    assert await first == "A"
    duplicate = pause_first_registration and not keep_pending
    assert starts == (["A", "B"] if duplicate else ["A"])
    assert second == ("B" if duplicate else "A")
    print("registration paused", pause_first_registration, "keep pending", keep_pending,
          "starts", starts, "reply ids", "A", second)
    finished.set()
    await asyncio.gather(*tasks)


async def main(repo):
    for paused in (False, True):
        for keep in (False, True):
            await asyncio.wait_for(trial(repo, paused, keep), timeout=5)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(main(parser.parse_args().checkout))
