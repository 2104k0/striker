"""Run the suggested Open WebUI backend fixture up to stream reconstruction.

Pinned Python and the actual append script, under Lua with an in-memory Redis
command double. No network, server, worker or proposed change is involved.
"""
from argparse import ArgumentParser
import asyncio
from itertools import groupby
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from snapshot_probe import excerpt


def lua_string(data):
    return '"' + ''.join('\\%03d' % b for b in data) + '"'


class Store:
    async def set(self, key, payload, ex):
        assert key == "streams:R" and ex == 600
        self.value = payload

    async def eval(self, script, count, key, size, delta, ttl):
        assert count == 1 and key == "streams:R" and ttl == 600
        header = f"""local s = {lua_string(self.value)}
local KEYS = {{"streams:R"}}
local ARGV = {{"{size}", {lua_string(delta)}, "{ttl}"}}
local expired, redis = false, {{}}
function redis.call(name, key, arg)
    assert(key == KEYS[1])
    if name == 'strlen' then return #s end
    if name == 'append' then s = s .. arg; return #s end
    if name == 'expire' then assert(tonumber(arg) == 600); expired = true; return 1 end
    error(name)
end
local function append()
"""
        footer = """
end
local success = append()
assert((success == 1) == expired)
io.write(success, s)
"""
        lua = shutil.which("lua") or shutil.which("texlua")
        if not lua:
            raise RuntimeError("Need Lua or texlua to run the original append script")
        with TemporaryDirectory() as folder:
            file = Path(folder) / "append.lua"
            file.write_text(header + script + footer, encoding="utf-8")
            result = subprocess.run([lua, str(file)], cwd=folder, check=True,
                                    stdout=subprocess.PIPE, timeout=10).stdout
        assert result[:1] in (b"0", b"1")
        self.value = result[1:]
        return int(result[:1])


async def run(repo):
    src = repo / "backend/open_webui"
    routines = excerpt(src / "runs.py",
                       "d6dea9c9ee9e35bd761f11dc2b4b2d4fa9551f94d54b6bc083beec01b21a9588", 204, 298)
    reduce_event = excerpt(src / "utils/response.py",
                           "516c7e8a710352b7f22c9c09e4cb97ade8efa060ccac9e6db7523238760c1670", 486, 882)
    scope = dict(Redis=Store, REDIS_RESPONSE_STREAMS_KEY="streams", REDIS_RESPONSE_STREAM_TTL=600,
                 RedisClusterException=OSError, RedisError=OSError, groupby=groupby, JSONCodec=json,
                 dumps_bytes=lambda x: json.dumps(x, separators=(",", ":")).encode())
    exec(compile(reduce_event, "response.py", "exec"), scope)
    exec(compile(routines, "runs.py", "exec"), scope)
    store = Store()
    kind = "response.output_text.delta"
    for with_size, expected in [(False, (1, "Hello")), (True, (2, "Hello world"))]:
        output = [dict(type="message", role="assistant", content=[dict(type="output_text", text="Hello")])]
        size = await scope["save_response_stream"](store, "R", "C", "M", output, sequence=1)
        assert size == len(store.value) > 0
        events = [dict(type=kind, delta=" world", sequence=2)]
        result = await scope["append_response_stream"](store, "R", events, **({"size": size} if with_size else {}))
        assert result == (len(store.value) if with_size else 0)
        data = scope["load_response_stream"](store.value)
        observed = data["sequence"], data["output"][0]["content"][0]["text"]
        assert observed == expected
        print("saved size supplied:", with_size, "event:", kind, "snapshot:", observed)
        if with_size:
            previous = store.value
            assert await scope["append_response_stream"](store, "R", events, size=size) == 0
            assert store.value == previous
            print("retry with stale size: not appended")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    asyncio.run(run(parser.parse_args().checkout))
