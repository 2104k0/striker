"""One transport reachable through three different client slots.

Use the real pinned clients. The wrappers below only model the lifecycle in
the two design alternatives; no cache is installed in the library, no network.
"""
from argparse import ArgumentParser
import asyncio
from hashlib import sha256
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contract_probe import load_httpx


def exercise(httpx):
    class Underlying(httpx.BaseTransport, httpx.AsyncBaseTransport):
        def __init__(self):
            self.entered = self.exited = self.closed = 0

        def __enter__(self):
            self.entered += 1
            return self

        async def __aenter__(self):
            self.entered += 1
            return self

        def __exit__(self, *error):
            self.exited += 1
            super().__exit__(*error)

        async def __aexit__(self, *error):
            self.exited += 1
            await super().__aexit__(*error)

        def close(self):
            self.closed += 1

        async def aclose(self):
            self.closed += 1

    class Wrapper(httpx.BaseTransport, httpx.AsyncBaseTransport):
        def __init__(self, inner):
            self.inner, self.closed = inner, False

        def close(self):
            if not self.closed:
                self.closed = True
                self.inner.close()

        async def aclose(self):
            if not self.closed:
                self.closed = True
                await self.inner.aclose()

        def __enter__(self):
            self.inner.__enter__()
            return self

        async def __aenter__(self):
            await self.inner.__aenter__()
            return self

        def __exit__(self, *error):
            self.inner.__exit__(*error)

        async def __aexit__(self, *error):
            await self.inner.__aexit__(*error)

    def prepare(cls, policy):
        base = Underlying()
        c = cls(transport=base, mounts={"https://one.invalid": base, "https://two.invalid": base,
                                      "https://fallback.invalid": None}, trust_env=False)
        seen = {}

        def wrap(t):
            if t is None or policy == "stock":
                return t
            if policy == "per slot":
                return Wrapper(t)
            if id(t) not in seen:
                seen[id(t)] = Wrapper(t)
            return seen[id(t)]

        c._transport = wrap(c._transport)
        c._mounts = {k: wrap(t) for k, t in c._mounts.items()}
        routes = [c._transport_for_url(httpx.URL(f"https://{name}.invalid"))
                  for name in ("one", "two", "fallback")]
        assert routes[-1] is c._transport
        assert len({id(t) for t in routes}) == (3 if policy == "per slot" else 1)
        return c, base

    def check(kind, policy, context, base):
        observed = (base.entered, base.exited, base.closed)
        expected = (3, 3, 3) if context else (0, 0, 1 if policy == "shared" else 3)
        print(kind, policy, "context" if context else "explicit", observed)
        assert expected == observed

    def sync(policy, context):
        c, base = prepare(httpx.Client, policy)
        if context:
            with c:
                pass
        else:
            c.close()
        check("sync", policy, context, base)

    async def asynchronous(policy, context):
        c, base = prepare(httpx.AsyncClient, policy)
        if context:
            async with c:
                pass
        else:
            await c.aclose()
        check("async", policy, context, base)

    for policy in ("stock", "per slot", "shared"):
        for context in (False, True):
            sync(policy, context)
            asyncio.run(asynchronous(policy, context))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    root = parser.parse_args().checkout
    base = (root / "httpx/_transports/base.py").read_bytes().replace(b"\r\n", b"\n")
    if sha256(base).hexdigest() != "9194bf54c6d58987c5e7bd29a205022756ee973fb26df2f9d4faacf7292d79b5":
        raise ValueError("Expected the registered HTTPX base transport")
    exercise(load_httpx(root))
