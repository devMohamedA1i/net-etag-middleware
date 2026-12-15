import asyncio

from net_etag_middleware import EtagMiddleware, compute_etag, etag_matches
from net_etag_middleware.cli import main


async def ok_app(scope, receive, send):
    await send(
        {
            "type": "http.response.start",
            "status": 200,
            "headers": [(b"content-type", b"text/plain")],
        }
    )
    await send({"type": "http.response.body", "body": b"hello-cache"})


def call(app, headers=(), method="GET"):
    sent = []

    async def receive():
        return {"type": "http.request", "body": b""}

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": method, "path": "/", "headers": list(headers)}
    asyncio.run(app(scope, receive, send))
    return sent


def test_etag_helpers():
    etag = compute_etag(b"hello")
    assert etag.startswith('"') and etag.endswith('"')
    assert etag_matches(f'W/{etag}, "other"', etag)
    assert etag_matches("*", etag)
    assert not etag_matches('"nope"', etag)


def test_conditional_get():
    app = EtagMiddleware(ok_app)
    first = call(app)
    headers = {k.decode(): v.decode() for k, v in first[0]["headers"]}
    etag = headers["etag"]
    second = call(app, headers=((b"if-none-match", etag.encode()),))
    assert second[0]["status"] == 304
    assert second[1]["body"] == b""
    head = call(app, method="HEAD")
    assert head[1]["body"] == b""
    lengths = {k.decode(): v.decode() for k, v in head[0]["headers"]}
    assert lengths["content-length"] == str(len(b"hello-cache"))


def test_cli(capsys):
    assert main(["--json"]) == 0
    assert "[200, 304]" in capsys.readouterr().out
