"""A byte count is not a snapshot identity.

Use the unmodified pinned functions and Lua script with the same in-memory
Redis command double as append_probe. This is a contract counterexample
under explicit replacement, not evidence that two writers occur in production.
"""
from argparse import ArgumentParser
import asyncio
import copy
from itertools import groupby
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "draft-first/owui"))
from append_probe import Store, excerpt  # noqa: E402


def load(repo):
    src = repo / "backend/open_webui"
    routines = excerpt(src / "runs.py",
                       "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 204, 298)
    reduce_event = excerpt(src / "utils/response.py",
                           "516c7e8a710352b7f22c9c09e4cb97ade8efa060ccac9e6db7523238760c1670", 486, 882)
    scope = dict(Redis=Store, REDIS_RESPONSE_STREAMS_KEY="streams", REDIS_RESPONSE_STREAM_TTL=600,
                 RedisClusterException=OSError, RedisError=OSError, groupby=groupby, JSONCodec=json,
                 copy=copy, response_streams={},
                 dumps_bytes=lambda x: json.dumps(x, separators=(",", ":")).encode())
    exec(compile(reduce_event, "response.py", "exec"), scope)
    exec(compile(routines, "runs.py", "exec"), scope)
    return scope


async def trial(scope, store, replacement, fresh):
    async def save(text, sequence):
        output = [dict(type="message", role="assistant", content=[dict(type="output_text", text=text)])]
        return await scope["save_response_stream"](store, "R", "C", "M", output, sequence)

    def observed():
        data = (scope["load_response_stream"](store.value) if store else scope["response_streams"]["R"])
        return data["sequence"], data["output"][0]["content"][0]["text"]

    old = await save("A", 5)
    new = await save(replacement, 9)
    assert observed() == (9, replacement)
    if store:
        assert (old == new) == (replacement == "B")
    else:
        assert old == new == 1

    sequence = 10 if fresh else 6
    events = [dict(type="response.output_text.delta", delta="!", sequence=sequence)]
    size = new if fresh else old
    accepted = await scope["append_response_stream"](store, "R", events, size=size)
    assert bool(accepted) == (not store or fresh or replacement == "B")
    assert observed() == ((sequence, replacement + "!") if accepted else (9, replacement))
    print("lua" if store else "memory", "saved", old, new,
          "delta", sequence, "accepted", bool(accepted), "read", observed())

    if accepted and store:
        # Original expected size now differs. The exact same retry is rejected.
        before = store.value
        assert not await scope["append_response_stream"](store, "R", events, size=size)
        assert store.value == before


async def run(repo):
    scope = load(repo)
    for store in (Store(), None):
        for replacement in ("B", "BB"):
            for fresh in (False, True):
                await trial(scope, store, replacement, fresh)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
