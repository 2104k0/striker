"""Trace HTTPX Client.stream and AsyncClient.stream on a controlled in-memory transport.

Run with a clean, trusted, pinned checkout and its ordinary dependencies installed.
No actual HTTP requests, upstream API, persistent cache or real account data.
"""
from argparse import ArgumentParser
import asyncio
from hashlib import sha256
from pathlib import Path
import sys


def load_httpx(root):
    for name, expected in {
        "_models.py": "af118b075a5bcece608acbc989b221703935cbea128a4a98ca21a23ff3e860ac",
        "_client.py": "ed717b3ac00debb48d089daeb4dd7fbaf47cb5642ebc4a6e76f3a2fc6cfc0f70",
        "_transports/mock.py": "3d3a34779ebb4484d7c46ae48ba90deffebbc300317f088c0dcb972626428c4a",
    }.items():
        data = (root / "httpx" / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Wrong HTTPX checkout: {name}")
    sys.path.insert(0, str(root))
    import httpx
    assert Path(httpx.__file__).resolve().parent == root / "httpx"
    return httpx


def exercise(httpx):
    class Spy(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, mode):
            self.mode = mode
            self.events = []
            self.calls = 0

        def handle(self, request):
            self.calls += 1
            self.response = httpx.Response(200, stream=self, headers={"content-length": "2"})
            return self.response

        def __iter__(self):
            assert self.response.is_stream_consumed
            for part in (b"A", b"B"):
                self.events.append(part.decode())
                yield part
            if self.mode == "late_error":
                raise httpx.ReadError("controlled failure after the declared length")
            self.events.append("EOF")

        async def __aiter__(self):
            for part in self:
                yield part

        def close(self):
            self.events.append("close")

        async def aclose(self):
            self.close()

        def verify(self, kind):
            expected = {
                "early": ["A", "close"], "two": ["A", "B", "close"],
                "late_error": ["A", "B", "close"], "complete": ["A", "B", "EOF", "close"],
            }
            r = self.response
            assert self.calls == 1 and self.events == expected[self.mode]
            assert r.is_stream_consumed and r.is_closed
            assert r.num_bytes_downloaded == (1 if self.mode == "early" else 2)
            print(kind, self.mode, "bytes", r.num_bytes_downloaded,
                  "consumed", r.is_stream_consumed, "closed", r.is_closed, self.events)

    endpoint = "https://example.invalid/body"

    def sync(mode):
        spy = Spy(mode)
        with httpx.Client(transport=httpx.MockTransport(spy.handle), trust_env=False) as client:
            try:
                with client.stream("GET", endpoint) as r:
                    assert not r.is_stream_consumed and not spy.events
                    parts = r.iter_raw()
                    if mode in ("early", "two"):
                        assert next(parts) == b"A"
                        if mode == "two":
                            assert next(parts) == b"B"
                    else:
                        assert b"".join(parts) == b"AB" and mode == "complete"
            except httpx.ReadError:
                assert mode == "late_error"
        spy.verify("Client")

    async def asynchronous(mode):
        spy = Spy(mode)
        async with httpx.AsyncClient(transport=httpx.MockTransport(spy.handle), trust_env=False) as client:
            try:
                async with client.stream("GET", endpoint) as r:
                    assert not r.is_stream_consumed and not spy.events
                    parts = r.aiter_raw()
                    if mode in ("early", "two"):
                        assert await anext(parts) == b"A"
                        if mode == "two":
                            assert await anext(parts) == b"B"
                    else:
                        assert b"".join([part async for part in parts]) == b"AB" and mode == "complete"
            except httpx.ReadError:
                assert mode == "late_error"
        spy.verify("AsyncClient")

    for mode in ("early", "two", "late_error", "complete"):
        sync(mode)
        asyncio.run(asynchronous(mode))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
