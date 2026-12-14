"""Does the first GET reach the new EOF path in this HTTPX test fixture?

Real pinned clients, in-memory transport. Record only the events at a response
stream installed after the underlying transport returns. No cache or network.
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/fixture"
    headers = {"Cache-Control": "max-age=0", "ETag": '"v1"'}

    class Observe(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, stream):
            self.inner = stream
            self.events = []

        def __iter__(self):
            for chunk in self.inner:
                self.events.append(chunk)
                yield chunk
            self.events.append("EOF")

        async def __aiter__(self):
            async for chunk in self.inner:
                self.events.append(chunk)
                yield chunk
            self.events.append("EOF")

        def close(self):
            self.events.append("close")
            self.inner.close()

        async def aclose(self):
            self.events.append("close")
            await self.inner.aclose()

    class Instrument(httpx.BaseTransport, httpx.AsyncBaseTransport):
        def __init__(self, kind):
            self.kind = kind
            self.inner = httpx.MockTransport(self.handle)

        def handle(self, request):
            if self.kind == "content":
                return httpx.Response(200, headers=headers, content=b"one")
            return httpx.Response(200, headers=headers, stream=httpx.ByteStream(b"one"))

        def wrap(self, response):
            self.before = (response.is_stream_consumed, response.is_closed)
            response.stream = self.observer = Observe(response.stream)
            return response

        def handle_request(self, request):
            return self.wrap(self.inner.handle_request(request))

        async def handle_async_request(self, request):
            return self.wrap(await self.inner.handle_async_request(request))

        def close(self):
            self.inner.close()

        async def aclose(self):
            await self.inner.aclose()

        def verify(self, client, response):
            assert response.content == b"one" and response.headers["etag"] == '"v1"'
            consumed = self.kind == "content"
            assert self.before == (consumed, consumed)
            assert self.observer.events == ([] if consumed else [b"one", "EOF", "close"])
            print(client, self.kind, "initial consumed/closed", self.before, self.observer.events)

    def sync(kind):
        transport = Instrument(kind)
        with httpx.Client(transport=transport, trust_env=False) as client:
            response = client.get(url)
        transport.verify("Client", response)

    async def asynchronous(kind):
        transport = Instrument(kind)
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            response = await client.get(url)
        transport.verify("AsyncClient", response)

    for kind in ("content", "stream"):
        sync(kind)
        asyncio.run(asynchronous(kind))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
