"""Check a final message against a residual live snapshot, Open WebUI f8e9e6c.

The final-save snippet, live-store functions and merge are real. Upsert is an
in-memory double. The run list is an explicit precondition, not a server trace.
"""
from argparse import ArgumentParser
import asyncio
import copy
from pathlib import Path
import sys
from textwrap import dedent, indent
import time
from types import SimpleNamespace

from generation import output, snippets

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "draft-first/owui"))
from snapshot_probe import excerpt  # noqa: E402


class StopBeforeClear(Exception):
    pass


async def trial(repo, finish, cleared, listed):
    stored = {"id": "M", "done": False, "output": output("initial"), "meta": {"run_id": "R"}}
    actions = []

    async def upsert(chat, msg, data):
        assert (chat, msg) == ("C", "M")
        actions.append("upsert")
        stored.update(copy.deepcopy(data))

    env = dict(copy=copy, asyncio=asyncio, Redis=object, item_runs={"C": ["R"]}, response_streams={},
               Chats=SimpleNamespace(upsert_message_to_chat_by_id_and_message_id=upsert),
               metadata=dict(chat_id="C", message_id="M"), save_to_chat=True, time=time,
               response_stream_run_id="R", current_output=output("final"), usage=None,
               request=SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(redis=None))))
    snippets(repo, env)
    src = repo / "backend/open_webui"
    lines = excerpt(src / "runs.py",
                    "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 334, 343)
    exec(compile(lines, "runs.py", "exec"), env)
    clear = env["clear_response_stream"]

    async def boundary(redis, run_id):
        assert actions == ["upsert"] and stored["done"] and stored["output"] == output("final")
        if not cleared:
            raise StopBeforeClear
        actions.append("clear")
        await clear(redis, run_id)

    env["clear_response_stream"] = boundary
    end = excerpt(src / "utils/middleware.py",
                  "fc16257360ff5216836c3bfe804f03316a6fa84a54730305a2776ddc1d9be1c1", 6947, 6961)
    exec(compile("async def finish():\n" + indent(dedent(end), "    "), "middleware.py", "exec"), env)
    assert await env["save_response_stream"](None, "R", "C", "M", output("live"), sequence=9)
    if finish:
        try:
            await env["finish"]()
        except StopBeforeClear:
            assert not cleared
        assert actions == (["upsert", "clear"] if cleared else ["upsert"])
    assert ("R" in env["response_streams"]) == (not cleared)

    env["item_runs"]["C"] = ["R"] if listed else []
    streams = await env["get_response_streams_by_chat_id"](None, "C")
    assert len(streams) == int(listed and not cleared)
    chat = {"chat": {"history": {"messages": {"M": copy.deepcopy(stored)}},
                     "messages": [copy.deepcopy(stored)]}}
    result = env["apply_response_streams"](chat, streams)
    history = result["chat"]["history"]["messages"]["M"]
    legacy = result["chat"]["messages"][0]
    expected = "live" if streams else "final"
    for entry in (history, legacy):
        assert entry["output"] == output(expected) and entry["done"] == (not streams)
    assert result.get("stream_sequences") == ({"M": 9} if streams else None)
    print("saved", finish, "cleared", cleared, "listed", listed,
          "merged", expected, "done", history["done"])


async def run(repo):
    for case in [(False, False, True), (True, False, True), (True, False, False), (True, True, True)]:
        await trial(repo, *case)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
