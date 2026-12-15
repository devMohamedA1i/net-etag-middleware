"""ASGI ETag/conditional-request caching middleware."""

from __future__ import annotations

import hashlib
from datetime import UTC
from email.utils import parsedate_to_datetime


def compute_etag(body, weak=False):
    digest = hashlib.sha256(bytes(body)).hexdigest()
    return f'W/"{digest}"' if weak else f'"{digest}"'


def _normalize_etag(value):
    return value[2:] if value.startswith("W/") else value


def etag_matches(if_none_match, etag):
    if not if_none_match:
        return False
    target = _normalize_etag(etag.strip())
    for candidate in str(if_none_match).split(","):
        candidate = candidate.strip()
        if candidate == "*":
            return True
        if _normalize_etag(candidate) == target:
            return True
    return False


def _parse_http_date(value):
    try:
        moment = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.timestamp()


class EtagMiddleware:
    def __init__(self, app, weak=False):
        self.app = app
        self.weak = bool(weak)

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        request_headers = {
            k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])
        }
        captured = {"start": None, "body": bytearray()}

        async def capture(message):
            if message["type"] == "http.response.start":
                captured["start"] = message
            elif message["type"] == "http.response.body":
                captured["body"].extend(message.get("body") or b"")

        await self.app(scope, receive, capture)
        start = captured["start"]
        if start is None:
            return
        body = bytes(captured["body"])
        status = start.get("status", 200)
        headers = list(start.get("headers") or [])
        etag = compute_etag(body, weak=self.weak)
        header_map = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in headers}
        existing_etag = header_map.get("etag")
        if existing_etag:
            etag = existing_etag
        not_modified = False
        if_none = request_headers.get("if-none-match")
        if if_none and etag_matches(if_none, etag):
            not_modified = True
        elif not if_none and scope.get("method") in {"GET", "HEAD"}:
            since = request_headers.get("if-modified-since")
            modified = header_map.get("last-modified")
            if since and modified:
                since_ts = _parse_http_date(since)
                modified_ts = _parse_http_date(modified)
                if since_ts is not None and modified_ts is not None and modified_ts <= since_ts:
                    not_modified = True
        has_etag = any(k.decode("latin-1").lower() == "etag" for k, _ in headers)
        if not has_etag:
            headers.append((b"etag", etag.encode()))
        if scope.get("method") == "HEAD":
            body = b""
            headers = [
                (k, v) for k, v in headers if k.decode("latin-1").lower() != "content-length"
            ]
            headers.append((b"content-length", str(len(captured["body"])).encode()))
        if not_modified:
            await send({"type": "http.response.start", "status": 304, "headers": headers})
            await send({"type": "http.response.body", "body": b""})
            return
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})
