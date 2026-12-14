"""One proposed transport rule, one redirect. No cache or real network.

The outer transport adds a private revalidation header for /first only.
Does HTTPX retain this header in the visible request or copy it to /second?
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/first"
    key = "If-None-Match"
    etag = '"first"'

    class Validate(httpx.BaseTransport, httpx.AsyncBaseTransport):
        def __init__(self, copy_request):
            self.copy_request = copy_request
            self.sent = []
            self.inner = httpx.MockTransport(self.handle)

        def handle(self, request):
            self.sent.append((request.url.path, request.headers.get(key)))
            if request.url.path == "/first":
                return httpx.Response(302, headers={"Location": "/second"})
            assert request.url.path == "/second"
            return httpx.Response(200, stream=httpx.ByteStream(b"ok"))

        def conditional(self, request):
            if request.url.path == "/first":
                assert key not in request.headers
                if self.copy_request:
                    request = httpx.Request(request.method, request.url,
                                            headers=request.headers.copy(),
                                            stream=request.stream, extensions=request.extensions)
                request.headers[key] = etag
            return request

        def handle_request(self, request):
            return self.inner.handle_request(self.conditional(request))

        async def handle_async_request(self, request):
            return await self.inner.handle_async_request(self.conditional(request))

        def close(self):
            self.inner.close()

        async def aclose(self):
            await self.inner.aclose()

        def verify(self, client, response):
            assert response.content == b"ok" and len(response.history) == 1
            inherited = None if self.copy_request else etag
            assert self.sent == [("/first", etag), ("/second", inherited)]
            visible = [r.request.headers.get(key) for r in [*response.history, response]]
            assert visible == [inherited, inherited]
            label = "copy" if self.copy_request else "in place"
            print(client, label, "transport", self.sent, "visible requests", visible)

    def sync(copy_request):
        transport = Validate(copy_request)
        with httpx.Client(transport=transport, follow_redirects=True, trust_env=False) as client:
            response = client.get(url)
        transport.verify("Client", response)

    async def asynchronous(copy_request):
        transport = Validate(copy_request)
        async with httpx.AsyncClient(transport=transport, follow_redirects=True, trust_env=False) as client:
            response = await client.get(url)
        transport.verify("AsyncClient", response)

    for copy_request in (False, True):
        sync(copy_request)
        asyncio.run(asynchronous(copy_request))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
