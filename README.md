# net-etag-middleware

ASGI conditional-request caching middleware computing strong/weak ETags, answering If-None-Match with 304, and honouring If-Modified-Since. A Python package for networking, protocols, proxies, and parsers that runs locally, with a test suite designed to pass completely offline.

## Problem

Re-sending unchanged bodies wastes bandwidth. This middleware buffers responses, stamps a SHA-256 ETag, and short-circuits revalidations to 304 — the way HTTP caches expect.

## Quickstart

1. Install:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

2. Demo a conditional GET round trip:

```bash
net-etag-middleware --json
```

3. Weak validators:

```bash
net-etag-middleware --weak --json
```

## Architecture

Responses buffer through the middleware; an existing downstream ETag wins, otherwise one is computed (weak prefix optional). Weak comparison matches `If-None-Match` candidates, `*` matches anything, and HEAD keeps Content-Length with an empty body.

## Usage

```python
from net_etag_middleware import EtagMiddleware

app = EtagMiddleware(app)
```

CLI flags: `--weak` and `--json`.

## License

Apache-2.0. See [LICENSE](LICENSE).
