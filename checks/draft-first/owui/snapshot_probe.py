"""Observe a failed SET during a full snapshot in the pinned Open WebUI code.

Two original snippets, a local SET double and an event recorder. No application
startup, real Redis server, Socket.IO transport, worker or external model.
"""
from argparse import ArgumentParser
import asyncio
from hashlib import sha256
import json
from pathlib import Path
from textwrap import dedent, indent
from types import SimpleNamespace


def excerpt(file, expected, first, last):
    data = file.read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Expected Open WebUI f8e9e6c: {file.name}")
    return "\n".join(data.decode("utf-8").splitlines()[first - 1:last]) + "\n"


class StorageError(Exception):
    pass


class Sink:
    def __init__(self, fail_second):
        self.fail_second = fail_second
        self.saved = None
        self.calls = []
        self.text = ""

    async def set(self, key, payload, ex):
        assert key == "streams:R" and ex == 600
        data = json.loads(payload)
        n = data["sequence"]
        self.calls.append(("SET", n))
        if self.fail_second and n == 2:
            raise StorageError("controlled failure")
        self.saved = data

    def full_output(self):
        return [{"type": "message", "text": self.text}]

    async def receive(self, event):
        assert event["type"] == "chat:completion"
        data = event["data"]
        assert data["output"] == self.full_output()
        self.calls.append(("emit", data["sequence"]))


def emitter(repo, sink):
    src = repo / "backend/open_webui"
    save = excerpt(src / "runs.py",
                   "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 204, 239)
    fragment = excerpt(src / "utils/middleware.py",
                       "fc16257360ff5216836c3bfe804f03316a6fa84a54730305a2776ddc1d9be1c1", 5048, 5072)
    # Restore the enclosing scope used by the two nested functions and nonlocal.
    wrapped = ("def bind():\n" + indent(dedent(fragment), "    ")
               + "    return emit_output_snapshot\n")
    state = SimpleNamespace(redis=sink)
    scope = dict(request=SimpleNamespace(app=SimpleNamespace(state=state)), response_stream_run_id="R",
                 chat_id="C", metadata={"message_id": "M"}, full_output=sink.full_output,
                 event_emitter=sink.receive, dumps_bytes=lambda data: json.dumps(data).encode(),
                 REDIS_RESPONSE_STREAMS_KEY="streams", REDIS_RESPONSE_STREAM_TTL=600,
                 RedisClusterException=StorageError, RedisError=StorageError, Any=object)
    exec(compile(save, "runs.py", "exec"), scope)
    exec(compile(wrapped, "middleware.py", "exec"), scope)
    return scope["bind"]()


async def run(repo):
    for fail in (False, True):
        sink = Sink(fail)
        emit = emitter(repo, sink)
        sink.text = "A"
        await emit()
        sink.text = "AB"
        await emit()
        assert sink.calls == [("SET", 1), ("emit", 1), ("SET", 2), ("emit", 2)]
        saved = (sink.saved["sequence"], sink.saved["output"][0]["text"])
        assert saved == ((1, "A") if fail else (2, "AB"))
        print(f"second SET {'failed' if fail else 'succeeded'}: emitted=2:AB, saved={saved[0]}:{saved[1]}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
