"""Two real HTTPX clients, different in-memory transports, identical HTTP input.

No storage or network. This tests what is observable at a transport boundary,
not the behaviour of an implemented cache or any real user's information.
"""
from argparse import ArgumentParser
import asyncio
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    origin = "https://example.invalid"
    url = origin + "/label"
    observed = []

    def unused(request):
        raise AssertionError("Unexpected fallback route")

    def options(label):
        def handle(request):
            observed.append((request.method, str(request.url), tuple(request.headers.raw)))
            assert "Cookie" not in request.headers and "Authorization" not in request.headers
            return httpx.Response(200, headers={"Cache-Control": "max-age=60"}, content=label)
        return dict(transport=httpx.MockTransport(unused), trust_env=False,
                    mounts={origin: httpx.MockTransport(handle)})

    def verify(client, responses):
        assert len(observed) == 2 and observed[0] == observed[1]
        assert [response.content for response in responses] == [b"A", b"B"]
        assert all("Vary" not in r.headers for r in responses)
        print(client, "identical method/URL/all raw request headers; different bodies: A, B")
        observed.clear()

    def sync():
        responses = []
        for label in (b"A", b"B"):
            with httpx.Client(**options(label)) as client:
                responses.append(client.get(url))
        verify("Client", responses)

    async def asynchronous():
        responses = []
        for label in (b"A", b"B"):
            async with httpx.AsyncClient(**options(label)) as client:
                responses.append(await client.get(url))
        verify("AsyncClient", responses)

    sync()
    asyncio.run(asynchronous())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
