"""CLI for net-etag-middleware."""

from __future__ import annotations

import argparse
import asyncio
import json

from . import __version__
from .core import EtagMiddleware


async def _ok_app(scope, receive, send):
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"text/plain")],
        }
    )
    await send({"type": "http.response.body", "body": b"hello-cache"})


def build_parser():
    p = argparse.ArgumentParser(
        prog="net-etag-middleware", description="Demo conditional GET handling."
    )
    p.add_argument("--weak", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    app = EtagMiddleware(_ok_app, weak=args.weak)
    statuses = []

    async def run():
        etag_holder = []
        for _headers in ([], None):
            sent = []

            async def receive():
                return {"type": "http.request", "body": b""}

            async def send(message, _sent=sent):
                _sent.append(message)

            request_headers = []
            if etag_holder:
                request_headers = [(b"if-none-match", etag_holder[0].encode())]
            scope = {"type": "http", "method": "GET", "path": "/", "headers": request_headers}
            await app(scope, receive, send)
            statuses.append(sent[0]["status"])
            if sent[0]["status"] == 200:
                for key, value in sent[0].get("headers", []):
                    if key.decode() == "etag":
                        etag_holder.append(value.decode())

    asyncio.run(run())
    result = {"statuses": statuses}
    print(json.dumps(result) if args.json else result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
