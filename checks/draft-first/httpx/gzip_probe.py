"""Check HTTPX replay boundaries. The mock returns wire bytes; no actual cache or network."""
from argparse import ArgumentParser
import asyncio
import gzip
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    url = "https://example.invalid/text"
    plain = b"one\ntwo\n"
    wire = gzip.compress(plain, mtime=0)
    headers = {"Content-Encoding": "gzip", "Content-Length": str(len(wire))}

    def send(request):
        mode = request.headers["x-fixture"]
        if mode == "content":
            return httpx.Response(200, headers=headers, content=wire)
        body = plain if mode == "decoded" else wire
        return httpx.Response(200, headers=headers, stream=httpx.ByteStream(body))

    def verify(client, seen, results):
        assert seen == [(True, True), (False, False), (False, False), (False, False)]
        assert results == ["StreamConsumed", wire, plain, "DecodingError"]
        print(client, "hook (closed, consumed):", seen, "content: StreamConsumed;",
              f"stream: {len(wire)} raw, {len(plain)} decoded; decoded + gzip: DecodingError")

    # A separate response each time: raw and decoded access consume the same stream.
    cases = [("content", True), ("stream", True), ("stream", False), ("decoded", False)]

    def sync():
        seen, results = [], []

        def observe(r):
            seen.append((r.is_closed, r.is_stream_consumed))

        with httpx.Client(transport=httpx.MockTransport(send), trust_env=False,
                          event_hooks={"response": [observe]}) as client:
            for mode, raw in cases:
                with client.stream("GET", url, headers={"x-fixture": mode}) as r:
                    try:
                        results.append(b"".join(r.iter_raw()) if raw else r.read())
                    except (httpx.StreamConsumed, httpx.DecodingError) as exc:
                        results.append(type(exc).__name__)
        verify("Client", seen, results)

    async def asynchronous():
        seen, results = [], []

        async def observe(r):
            seen.append((r.is_closed, r.is_stream_consumed))

        async with httpx.AsyncClient(transport=httpx.MockTransport(send), trust_env=False,
                                     event_hooks={"response": [observe]}) as client:
            for mode, raw in cases:
                async with client.stream("GET", url, headers={"x-fixture": mode}) as r:
                    try:
                        results.append(b"".join([x async for x in r.aiter_raw()]) if raw else await r.aread())
                    except (httpx.StreamConsumed, httpx.DecodingError) as exc:
                        results.append(type(exc).__name__)
        verify("AsyncClient", seen, results)

    sync()
    asyncio.run(asynchronous())


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    exercise(load_httpx(parser.parse_args().checkout.resolve(strict=True)))
