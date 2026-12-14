"""A GET started before a successful POST may finish *after* invalidation.

Exercise real HTTPX sync / async consumers with deliberately minimal transport
logic. Simulate a single atomic publication decision in one thread, not a
complete HTTP cache or a concurrency, disk or crash-safety implementation.
"""
from argparse import ArgumentParser
import asyncio
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/a"

    class Fill(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, data, commit):
            self.data, self.commit = data, commit

        def __iter__(self):
            yield self.data[:1]
            yield self.data[1:]
            self.commit()

        async def __aiter__(self):
            yield self.data[:1]
            yield self.data[1:]
            self.commit()

    class Model:
        def __init__(self, scenario, guarded):
            self.guarded, self.scenario = guarded, scenario
            self.data, self.entries, self.epoch = {url: b"A1"}, {}, Counter()
            self.gets = self.finishes = 0
            self.status = 500 if scenario == "failed" else 204
            self.target = url + "/other" if scenario == "elsewhere" else url

        def handle(self, request):
            key = str(request.url)
            if request.method == "POST":
                if self.status == 204:
                    self.data[key] = b"B2"
                    self.entries.pop(key, None)
                    # Invalidate even when the cache is *empty*.
                    self.epoch[key] += 1
                return httpx.Response(self.status)
            assert request.method == "GET" and key == url
            if key in self.entries:
                return httpx.Response(200, stream=httpx.ByteStream(self.entries[key]))
            self.gets += 1
            saved, body = self.epoch[key], self.data[key]

            def publish():
                self.finishes += 1
                # In a real shared store, compare + publication must be atomic.
                if not self.guarded or self.epoch[key] == saved:
                    self.entries[key] = body

            return httpx.Response(200, headers={"Cache-Control": "max-age=600"}, stream=Fill(body, publish))

        def before_next_read(self):
            assert self.finishes == (0 if self.scenario == "early" else 1)
            assert self.gets == 1

        def check(self, kind, result):
            rejected = self.scenario == "early" or self.guarded and self.scenario == "replaced"
            assert (result.content, self.gets) == ((b"B2", 2) if rejected else (b"A1", 1))
            stale = result.content != self.data[url]
            assert stale == (self.scenario == "replaced" and not self.guarded)
            print(kind, self.scenario, "generation" if self.guarded else "delete only",
                  "next", result.content, "origin", self.data[url], "GETs", self.gets)

    def sync(m):
        with httpx.Client(transport=httpx.MockTransport(m.handle), trust_env=False) as c:
            with c.stream("GET", url) as response:
                stream = response.iter_raw()
                assert next(stream) == b"A" and not m.entries and not m.finishes
                assert c.post(m.target).status_code == m.status
                if m.scenario != "early":
                    assert list(stream) == [b"1"]
            m.before_next_read()
            m.check("sync", c.get(url))

    async def asynchronous(m):
        async with httpx.AsyncClient(transport=httpx.MockTransport(m.handle), trust_env=False) as c:
            async with c.stream("GET", url) as response:
                stream = response.aiter_raw()
                assert await anext(stream) == b"A" and not m.entries and not m.finishes
                assert (await c.post(m.target)).status_code == m.status
                if m.scenario != "early":
                    assert [chunk async for chunk in stream] == [b"1"]
            m.before_next_read()
            m.check("async", await c.get(url))

    for name in ("replaced", "failed", "elsewhere", "early"):
        for guarded in (False, True):
            sync(Model(name, guarded))
            asyncio.run(asynchronous(Model(name, guarded)))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout))
