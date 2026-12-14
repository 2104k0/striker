"""Verify the boundary of a proposed Vary key on the pinned HTTPX clients.

Only local in-memory transports. Exercises the projection on two requests,
not an implementation of a cache, nor any network service or actual users.
"""
from argparse import ArgumentParser
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/variant"
    field = "X-View"
    inputs = [{}, {field: ""}]
    observed = []

    def respond(request):
        headers = request.headers
        fields = headers.get_list(field)
        raw_rest = tuple((k, v) for k, v in headers.raw if k.lower() != b"x-view")
        observed.append(((request.method, str(request.url), raw_rest), fields))
        body = b"explicit" if field in headers else b"default"
        return httpx.Response(200, headers={"Vary": field, "Cache-Control": "max-age=60"},
                              stream=httpx.ByteStream(body))

    def verify(client, responses):
        (first, missing), (second, empty) = observed
        assert first == second and missing == [] and empty == [""]
        assert [response.content for response in responses] == [b"default", b"explicit"]
        assert all(r.headers["vary"] == field for r in responses)
        joined = [sha256(", ".join(values).encode()).digest() for values in (missing, empty)]
        framed = [sha256(json.dumps(values).encode()).digest() for values in (missing, empty)]
        assert joined[0] == joined[1] and framed[0] != framed[1]
        print(client, 'missing [] vs empty [""]: default vs explicit; joined keys equal, list keys distinct')
        observed.clear()

    def sync():
        with httpx.Client(transport=httpx.MockTransport(respond), trust_env=False) as client:
            verify("Client", [client.get(url, headers=h) for h in inputs])

    async def asynchronous():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond), trust_env=False) as client:
            verify("AsyncClient", [await client.get(url, headers=h) for h in inputs])

    sync()
    asyncio.run(asynchronous())


def negative_control(httpx):
    """Deliberately ignore Vary; always include Accept-Encoding in the key."""
    url = "https://example.invalid/variant"
    values = ["gzip", "identity", "gzip"]
    for field in ("Accept-Encoding", "X-View"):
        calls = []
        memory = {}

        def flawed(request):
            key = request.headers["Accept-Encoding"]
            if key not in memory:
                # The origin varies only by 'field'. It may return plain text
                # even if the request accepts compressed representations.
                calls.append(request.url.path)
                memory[key] = request.headers[field].encode()
            return httpx.Response(200, headers={"Vary": field, "Cache-Control": "max-age=60"},
                                  stream=httpx.ByteStream(memory[key]))

        def headers(value):
            result = {"Accept-Encoding": "identity"}
            result[field] = value
            return result

        with httpx.Client(transport=httpx.MockTransport(flawed), trust_env=False) as client:
            bodies = [client.get(url, headers=headers(value)).text for value in values]
        passes = bodies == values and len(calls) == 2
        assert passes == (field == "Accept-Encoding")
        assert len(calls) == (2 if passes else 1)
        print("No Vary processing", field, len(calls), bodies, "passes" if passes else "fails")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    pinned = load_httpx(parser.parse_args().checkout.resolve(strict=True))
    exercise(pinned)
    negative_control(pinned)
