"""Tests for JavascriptInjectorMiddleware handling of Content-Encoding."""

from __future__ import annotations

import asyncio
import gzip
import zlib

from sphinx_autobuild.middleware import JavascriptInjectorMiddleware


WS_URL = "127.0.0.1:8000"


# ---------------------------------------------------------------------------
# Helpers: raw ASGI apps that return pre-built responses so we have full
# control over headers (no framework interference).
# ---------------------------------------------------------------------------


def _raw_asgi_app(status: int, headers: list[tuple[bytes, bytes]], body: bytes):
    """Return an ASGI app that sends exactly the given headers + body."""

    async def app(scope, receive, send):
        assert scope["type"] == "http"
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body, "more_body": False})

    return app


def _raw_asgi_app_chunked(
    status: int,
    headers: list[tuple[bytes, bytes]],
    chunks: list[bytes],
):
    """Return an ASGI app that sends body in multiple chunks."""

    async def app(scope, receive, send):
        assert scope["type"] == "http"
        await send({"type": "http.response.start", "status": status, "headers": headers})
        for i, chunk in enumerate(chunks):
            is_last = i == len(chunks) - 1
            await send({"type": "http.response.body", "body": chunk, "more_body": not is_last})

    return app


def _call_middleware(app, ws_url: str = WS_URL):
    """Run the middleware and capture all messages it sends downstream."""
    middleware = JavascriptInjectorMiddleware(app, ws_url=ws_url)

    scope = {"type": "http", "method": "GET", "path": "/", "query_string": b"", "headers": []}

    async def receive():
        return {"type": "http.request", "body": b""}

    captured: list[dict] = []

    async def send(message: dict) -> None:
        captured.append(message)

    asyncio.get_event_loop().run_until_complete(middleware(scope, receive, send))

    # Separate start message from body messages for convenience.
    start_msg = captured[0]
    body_msgs = captured[1:]
    # Combine all body bytes.
    full_body = b"".join(m["body"] for m in body_msgs)
    # Build a header dict from the start message.
    headers_dict = {k.decode(): v.decode() for k, v in start_msg["headers"]}

    return start_msg, body_msgs, full_body, headers_dict


# ===================================================================
# 1. Gzip-encoded HTML response: middleware must NOT modify body or
#    Content-Length.
# ===================================================================


def test_gzip_html_not_modified():
    original_body = b"<html><body>hello</body></html>"
    compressed = gzip.compress(original_body)
    original_length = str(len(compressed))

    headers = [
        (b"content-type", b"text/html; charset=utf-8"),
        (b"content-encoding", b"gzip"),
        (b"content-length", original_length.encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, compressed)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    # Body must be exactly the compressed bytes — middleware left it alone.
    assert full_body == compressed
    # Content-Length must remain the original compressed length.
    assert hdrs["content-length"] == original_length
    # Cache-Control is still set.
    assert hdrs["cache-control"] == "no-cache"
    # No websocket script injected.
    assert b"websocket-reload" not in full_body


def test_deflate_html_not_modified():
    original_body = b"<html><body>deflate page</body></html>"
    compressed = zlib.compress(original_body)
    original_length = str(len(compressed))

    headers = [
        (b"content-type", b"text/html"),
        (b"content-encoding", b"deflate"),
        (b"content-length", original_length.encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, compressed)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    assert full_body == compressed
    assert hdrs["content-length"] == original_length
    assert b"websocket-reload" not in full_body


def test_brotli_html_not_modified():
    """Brotli-encoded HTML must not be touched."""
    fake_brotli = b"\x00\x01\x02fake-brotli-data"
    original_length = str(len(fake_brotli))

    headers = [
        (b"content-type", b"text/html"),
        (b"content-encoding", b"br"),
        (b"content-length", original_length.encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, fake_brotli)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    assert full_body == fake_brotli
    assert hdrs["content-length"] == original_length
    assert b"websocket-reload" not in full_body


# ===================================================================
# 2. Plain text/html (no Content-Encoding): script IS injected and
#    Content-Length is updated accordingly.
# ===================================================================


def test_plain_html_script_injected():
    original_body = b"<html><body>plain page</body></html>"
    original_length = len(original_body)

    headers = [
        (b"content-type", b"text/html; charset=utf-8"),
        (b"content-length", str(original_length).encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, original_body)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    assert full_body.startswith(original_body)
    assert b"websocket-reload" in full_body
    # Content-Length must equal original + injected script length.
    assert int(hdrs["content-length"]) == len(full_body)
    assert int(hdrs["content-length"]) > original_length


# ===================================================================
# 3. Content-Encoding: identity — treated as no encoding; script IS
#    injected.
# ===================================================================


def test_identity_encoding_script_injected():
    original_body = b"<html><body>identity</body></html>"
    original_length = len(original_body)

    headers = [
        (b"content-type", b"text/html"),
        (b"content-encoding", b"identity"),
        (b"content-length", str(original_length).encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, original_body)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    assert b"websocket-reload" in full_body
    assert int(hdrs["content-length"]) == len(full_body)


# ===================================================================
# 4. Non-HTML content types: no injection regardless of encoding.
# ===================================================================


def test_json_not_modified():
    body = b'{"key": "value"}'

    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode()),
    ]

    raw_app = _raw_asgi_app(200, headers, body)
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    assert full_body == body
    assert hdrs["content-length"] == str(len(body))


# ===================================================================
# 5. Chunked / multi-segment body: script only appended on the last
#    chunk (more_body=False).
# ===================================================================


def test_chunked_html_script_only_on_last_chunk():
    chunk1 = b"<html><body>part1"
    chunk2 = b"part2</body></html>"

    headers = [
        (b"content-type", b"text/html; charset=utf-8"),
        # No Content-Length — chunked transfer.
    ]

    raw_app = _raw_asgi_app_chunked(200, headers, [chunk1, chunk2])
    _start, body_msgs, full_body, hdrs = _call_middleware(raw_app)

    # Both original chunks' content must be present.
    assert chunk1 in full_body
    assert chunk2 in full_body
    # Script must appear exactly once, at the very end.
    assert full_body.count(b"websocket-reload") == 1
    assert full_body.endswith(b"</script>\n")
    # The first body message should NOT contain the script.
    assert b"websocket-reload" not in body_msgs[0]["body"]
    # The last body message should contain the script.
    assert b"websocket-reload" in body_msgs[-1]["body"]


# ===================================================================
# 6. Gzip chunked: no injection even across multiple chunks.
# ===================================================================


def test_gzip_chunked_not_modified():
    original = b"<html>chunk1</html>"
    compressed = gzip.compress(original)
    mid = len(compressed) // 2
    chunk1 = compressed[:mid]
    chunk2 = compressed[mid:]

    headers = [
        (b"content-type", b"text/html"),
        (b"content-encoding", b"gzip"),
    ]

    raw_app = _raw_asgi_app_chunked(200, headers, [chunk1, chunk2])
    _start, _bodies, full_body, hdrs = _call_middleware(raw_app)

    # Body must be exactly the two chunks concatenated, no script.
    assert full_body == compressed
    assert b"websocket-reload" not in full_body
