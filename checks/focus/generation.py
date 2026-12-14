"""One message, two generations in Open WebUI. No database or live worker.

Run selected hash-checked functions from the pinned checkout. The overlap of
old and new streams is a precondition supplied by this fixture, not evidence
that two actual requests can trigger the race through the application.
"""
import argparse
import asyncio
from contextlib import asynccontextmanager
import copy
from hashlib import sha256
from pathlib import Path
from textwrap import dedent
from types import SimpleNamespace


def snippets(repo, env):
    files = (
        ("utils/chat_id.py", "8e5026d3878bb60b49017f45ffb4414c2cb3b8e084d9170b5e3d70d6f5a8f7f8",
         [(1, 16)]),
        ("utils/misc.py", "f8baa558e21426fca501612d5fe1b202a1d93f3b14addae90820cff321659dcd",
         [(262, 282)]),
        ("main.py", "5154780c835fab27e0e1ad9f1ee78fd661246dda73d5778d3e190e7f590728c0",
         [(1675, 1691)]),
        ("runs.py", "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588",
         [(195, 239), (300, 331), (346, 396)]),
        ("routers/chats.py", "c5030a0fc0a6c64ffc094cca0bc27a13862549f8a68332847b48c9eb2df7ce85",
         [(108, 139)]),
    )
    for name, digest, ranges in files:
        source = (repo / "backend/open_webui" / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(source).hexdigest() != digest:
            raise ValueError(f"Expected Open WebUI f8e9e6c: {name}")
        lines = source.decode("utf-8").splitlines()
        for low, high in ranges:
            exec(compile(dedent("\n".join(lines[low - 1:high])) + "\n", name, "exec"), env)


def output(text):
    return [{"type": "message", "content": [{"type": "output_text", "text": text}]}]


async def probe(repo):
    message = dict(id="M", meta={"run_id": "old"}, done=True, content="saved", output=output("saved"))

    @asynccontextmanager
    async def edit(chat, mid):
        assert (chat, mid) == ("C", "M")
        yield message

    env = dict(copy=copy, asyncio=asyncio, Redis=object, item_runs={"C": ["old"]}, response_streams={}, agent_model=None,
               Chats=SimpleNamespace(edit_message_output=edit),
               metadata=dict(chat_id="C", assistant_message_id="M"))
    snippets(repo, env)
    save = env["save_response_stream"]
    read = env["get_response_streams_by_chat_id"]
    merge = env["apply_response_streams"]
    assert await save(None, "old", "C", "M", output("older"), 9)
    await env["continue_assistant_message"]("M", "new")
    assert message["meta"]["run_id"] == "new" and not message["done"]

    async def examine(order, expected, before_snapshot=False):
        env["item_runs"]["C"] = order
        rows = await read(None, "C")
        assert all("run_id" not in row for row in rows)
        # In this controlled non-Redis branch every requested id has exactly
        # one row, in the supplied order. Reattach ids only for the two proposals.
        by_id = dict(zip(order, rows, strict=True))
        chat = {"chat": {"history": {"messages": {"M": message}}}}

        def apply(selection):
            result = merge(copy.deepcopy(chat), selection)
            text = result["chat"]["history"]["messages"]["M"]["content"]
            return text, result.get("stream_sequences", {}).get("M")

        current = apply(rows)
        owner = by_id.get(message["meta"]["run_id"])
        fallback = apply([owner or max(rows, key=lambda row: row["sequence"])])
        strict = apply([owner] if owner else [])
        assert current == expected
        assert fallback == (("older", 9) if before_snapshot else ("current", 1))
        assert strict == (("saved", None) if before_snapshot else ("current", 1))
        print(order, "existing", current, "owner_or_highest", fallback, "owner_only", strict)

    await examine(["old"], ("older", 9), before_snapshot=True)
    assert await save(None, "new", "C", "M", output("current"), 1)
    await examine(["old", "new"], ("current", 1))
    await examine(["new", "old"], ("older", 9))

    # A chat, not a single response, is the item key at main.py:1942–1947.
    # A second response in that chat is unrelated to the one being replaced.
    for scope in ("old", "M", "C", "individual"):
        futures = {run: asyncio.get_running_loop().create_future() for run in ("old", "sibling")}
        env["item_runs"] = {"C": list(futures)}
        env["runs"] = dict(futures)
        if scope == "individual":
            await env["stop_run"](None, "old")
        else:
            await env["stop_item_runs"](None, scope)
        cancelled = [name for name, f in futures.items() if f.cancelled()]
        assert cancelled == {"C": ["old", "sibling"], "individual": ["old"]}.get(scope, [])
        print("stop scope", scope, "cancelled", cancelled)
        for f in futures.values():
            if not f.done():
                f.set_result(None)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions; run without -O")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    asyncio.run(probe(parser.parse_args().repo))
