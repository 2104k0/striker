"""Observe a 304 side effect and replay using the pinned HTTPX clients.

MockTransport supplies three controlled replies. The last simulates replay
with or without the first Set-Cookie. No cache, account or real HTTP service.
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def scenario(httpx, strip):
    seen = []
    observed = []
    url = "https://example.invalid/tile"
    jar = None

    def send(request):
        assert request.headers["x-view"] == "compact"
        seen.append(request.headers.get("cookie"))
        meta = {"ETag": '"tile-1"', "Vary": "X-View", "Set-Cookie": "theme=old; Path=/"}
        if len(seen) == 1:
            return httpx.Response(200, headers=meta, content=b"tile")
        if len(seen) == 2:
            assert request.headers["if-none-match"] == '"tile-1"'
            return httpx.Response(304, headers={"Set-Cookie": "theme=new; Path=/"})
        assert len(seen) == 3
        if strip:
            del meta["Set-Cookie"]
        return httpx.Response(200, headers=meta, content=b"tile")

    def before(request):
        assert "x-view" not in request.headers
        request.headers["x-view"] = "compact"

    def after(response):
        observed.append((response.status_code, jar.get("theme")))

    async def before_async(request):
        before(request)

    async def after_async(response):
        after(response)

    def verify(client):
        assert seen == [None, "theme=old", "theme=new"]
        assert observed == [(200, "old"), (304, "new"), (200, "new" if strip else "old")]
        print(type(client).__name__, "replay cookie:", not strip, "response hooks:", observed)

    with httpx.Client(transport=httpx.MockTransport(send), trust_env=False,
                      event_hooks={"request": [before], "response": [after]}) as client:
        jar = client.cookies
        client.get(url)
        client.get(url, headers={"If-None-Match": '"tile-1"'})
        client.get(url)
        verify(client)

    async def run_async():
        nonlocal jar
        async with httpx.AsyncClient(transport=httpx.MockTransport(send), trust_env=False,
                                     event_hooks={"request": [before_async],
                                                  "response": [after_async]}) as client:
            jar = client.cookies
            await client.get(url)
            await client.get(url, headers={"If-None-Match": '"tile-1"'})
            await client.get(url)
            verify(client)

    seen.clear()
    observed.clear()
    asyncio.run(run_async())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    package = load_httpx(parser.parse_args().checkout.resolve())
    for remove in False, True:
        scenario(package, remove)
