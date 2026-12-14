"""Reader vs eviction after HTTPX returns headers, before the first body byte.

Uses real Client.stream / AsyncClient.stream and temporary files. The cache
transport is a tiny model, not an existing HTTPX feature or production code.
The two-byte I/O is deliberately synchronous inside this sequential fixture;
it is not an event-loop performance test. No network is needed.
"""
from argparse import ArgumentParser
import asyncio
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx
from generation_probe import publish, replace


def exercise(httpx):
    url = "https://example.invalid/item"

    class Reader(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, path, mode):
            self.path = path
            self.mode = mode
            self.file = path.open("rb") if mode == "pin" else None
            self.started = self.closed = False

        def read(self):
            self.started = True
            if self.file is not None:
                return self.file.read()
            if self.mode == "lazy":
                return self.path.read_bytes()
            # A tempting "repair": follow the new pointer after lookup.
            return (self.path.parent / current()["path"]).read_bytes()

        def __iter__(self):
            yield self.read()

        async def __aiter__(self):
            yield self.read()

        def close(self):
            if self.file is not None:
                self.file.close()
            self.closed = True

        async def aclose(self):
            self.close()

    def current():
        return json.loads(index.read_bytes())

    def send(request):
        item = current()
        reader = Reader(root / item["path"], mode)
        readers.append(reader)
        return httpx.Response(200, headers={"ETag": item["etag"]}, stream=reader)

    def switch(response):
        # The caller already has the v1 response headers, but hasn't iterated.
        assert not readers[-1].started and not response.is_stream_consumed
        assert response.headers["etag"] == '"v1"'
        new = root / "body-2"
        replace(new, b"CD")
        publish(index, '"v2"', new)
        try:
            old.unlink()
        except PermissionError:
            # E.g. Windows: collect in a later pass after the file is closed.
            if mode != "pin":
                raise

    async def async_case():
        async with httpx.AsyncClient(transport=httpx.MockTransport(send), trust_env=False) as client:
            async with client.stream("GET", url) as response:
                switch(response)
                return await response.aread()

    def sync_case():
        with httpx.Client(transport=httpx.MockTransport(send), trust_env=False) as client:
            with client.stream("GET", url) as response:
                switch(response)
                return response.read()

    for client in ("Client", "AsyncClient"):
        for mode, expected in (("lazy", "missing"), ("follow", b"CD"), ("pin", b"AB")):
            with TemporaryDirectory() as work:
                readers = []
                root = Path(work)
                old, index = root / "body-1", root / "meta.json"
                replace(old, b"AB")
                publish(index, '"v1"', old)
                try:
                    value = sync_case() if client == "Client" else asyncio.run(async_case())
                except FileNotFoundError as e:
                    assert Path(e.filename) == old and mode == "lazy"
                    value = "missing"
                assert len(readers) == 1 and readers[0].closed and value == expected, value
                print(client, mode, "ETag v1 body:", value)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
