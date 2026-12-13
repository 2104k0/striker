"""When raw EOF, stream close and successful decoding are different observations.

No network or cache implementation. Requires zstandard and a trusted HTTPX checkout.
"""
from argparse import ArgumentParser
import asyncio
from hashlib import sha256
from pathlib import Path
import sys

import zstandard

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/text"
    plain = b"one\ntwo\n"
    full = zstandard.ZstdCompressor(write_checksum=True).compress(plain)
    events = []

    class Body(httpx.SyncByteStream, httpx.AsyncByteStream):
        def __init__(self, value):
            self.value = value

        def __iter__(self):
            yield self.value
            events.append("raw EOF")

        async def __aiter__(self):
            for chunk in self:
                yield chunk

        def close(self):
            events.append("closed")

        async def aclose(self):
            self.close()

    def send(request):
        wire = full[:-1] if request.headers["x-fixture"] == "short" else full
        headers = {"Content-Encoding": "zstd", "Content-Length": str(len(wire))}
        events.append(len(wire))
        return httpx.Response(200, headers=headers, stream=Body(wire))

    def verify(client, case, response):
        assert response.is_closed and response.is_stream_consumed
        assert response.num_bytes_downloaded == int(response.headers["Content-Length"])
        error = "Zstandard data is incomplete"
        prefix = [len(full) - int(case == "short"), "raw EOF", "closed"]
        assert events == prefix + [error if case == "short" else plain], events
        print(client, case, events)
        events.clear()

    cases = ["intact", "short"]
    with httpx.Client(transport=httpx.MockTransport(send), trust_env=False) as client:
        for case in cases:
            with client.stream("GET", url, headers={"x-fixture": case}) as response:
                try:
                    events.append(response.read())
                except httpx.DecodingError as exc:
                    events.append(str(exc))
                verify("Client", case, response)

    async def asynchronous():
        async with httpx.AsyncClient(transport=httpx.MockTransport(send), trust_env=False) as client:
            for case in cases:
                async with client.stream("GET", url, headers={"x-fixture": case}) as response:
                    try:
                        events.append(await response.aread())
                    except httpx.DecodingError as exc:
                        events.append(str(exc))
                    verify("AsyncClient", case, response)

    asyncio.run(asynchronous())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    folder = parser.parse_args().checkout.resolve(strict=True)
    data = (folder / "httpx" / "_decoders.py").read_bytes().replace(b"\r\n", b"\n")
    if sha256(data).hexdigest() != "a74757f08d0d1077b1b37506a784ac66eb62321b17aeb5a5ebe1a7a956f488a3":
        raise ValueError("Wrong HTTPX decoder checkout")
    exercise(load_httpx(folder))
