"""Tests for JavascriptInjectorMiddleware with Content-Encoding."""

from __future__ import annotations

import asyncio
import gzip

from starlette.testclient import TestClient
from starlette.types import ASGIApp, Receive, Scope, Send

from sphinx_autobuild.middleware import JavascriptInjectorMiddleware

WS_URL = "127.0.0.1:8000"


def _make_app(
    body: bytes,
    content_type: str = "text/html",
    content_encoding: str | None = None,
) -> ASGIApp:
    """Create a minimal ASGI app returning a fixed response."""

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        headers = [
            (b"content-type", content_type.encode()),
            (b"content-length", str(len(body)).encode()),
        ]
        if content_encoding is not None:
            headers.append((b"content-encoding", content_encoding.encode()))
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": headers,
            }
        )
        await send(
            {
                "type": "http.response.body",
                "body": body,
            }
        )

    return app


def _make_chunked_app(chunks: list[bytes], content_type: str = "text/html") -> ASGIApp:
    """Create an ASGI app that sends body in multiple chunks."""

    async def app(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        await send(
            {
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    (b"content-type", content_type.encode()),
                ],
            }
        )
        for i, chunk in enumerate(chunks):
            is_last = i == len(chunks) - 1
            await send(
                {
                    "type": "http.response.body",
                    "body": chunk,
                    "more_body": not is_last,
                }
            )

    return app


async def _capture_asgi_messages(app: ASGIApp) -> list[dict]:
    """Run an ASGI app and capture all sent messages (raw, no decompression)."""
    messages: list[dict] = []

    scope = {"type": "http", "method": "GET", "path": "/", "headers": []}

    async def receive() -> dict:
        return {"type": "http.request", "body": b""}

    async def send(message: dict) -> None:
        messages.append(message)

    await app(scope, receive, send)
    return messages


def _get_header(message: dict, name: str) -> str | None:
    """Extract a header value from an http.response.start message."""
    for key, value in message.get("headers", []):
        if key.decode().lower() == name.lower():
            return value.decode()
    return None


class TestContentEncodingSkipsInjection:
    """When Content-Encoding is present, the middleware must not modify the body."""

    def test_gzip_encoded_response_not_modified(self):
        html = b"<html><body>Hello</body></html>"
        compressed = gzip.compress(html)
        inner = _make_app(compressed, content_type="text/html", content_encoding="gzip")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)

        messages = asyncio.run(_capture_asgi_messages(app))

        start_msg = messages[0]
        body_msg = messages[1]
        # Body must be the original compressed bytes, unmodified.
        assert body_msg["body"] == compressed
        assert _get_header(start_msg, "content-length") == str(len(compressed))

    def test_deflate_encoded_response_not_modified(self):
        html = b"<html><body>Hello</body></html>"
        inner = _make_app(html, content_type="text/html", content_encoding="deflate")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)

        messages = asyncio.run(_capture_asgi_messages(app))

        body_msg = messages[1]
        start_msg = messages[0]
        assert body_msg["body"] == html
        assert _get_header(start_msg, "content-length") == str(len(html))

    def test_br_encoded_response_not_modified(self):
        html = b"<html><body>Hello</body></html>"
        inner = _make_app(html, content_type="text/html", content_encoding="br")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)

        messages = asyncio.run(_capture_asgi_messages(app))

        body_msg = messages[1]
        start_msg = messages[0]
        assert body_msg["body"] == html
        assert _get_header(start_msg, "content-length") == str(len(html))


class TestPlainHtmlInjection:
    """text/html without Content-Encoding should still get the script injected."""

    def test_plain_html_gets_script(self):
        html = b"<html><body>Hello</body></html>"
        inner = _make_app(html, content_type="text/html")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)
        client = TestClient(app)

        response = client.get("/")

        assert response.status_code == 200
        assert b"websocket-reload" in response.content
        assert response.content.startswith(html)
        expected_length = len(html) + len(app.script)
        assert response.headers["content-length"] == str(expected_length)

    def test_non_html_not_modified(self):
        css = b"body { color: red; }"
        inner = _make_app(css, content_type="text/css")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)
        client = TestClient(app)

        response = client.get("/style.css")

        assert response.content == css
        assert b"websocket-reload" not in response.content

    def test_cache_control_always_set(self):
        """Cache-Control is always set regardless of Content-Encoding."""
        html = b"<html><body>Hello</body></html>"
        compressed = gzip.compress(html)
        inner = _make_app(compressed, content_type="text/html", content_encoding="gzip")
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)

        messages = asyncio.run(_capture_asgi_messages(app))

        start_msg = messages[0]
        assert _get_header(start_msg, "cache-control") == "no-cache"


class TestChunkedBody:
    """Multi-segment body: script injected only at the final chunk."""

    def test_chunked_html_gets_script_at_end(self):
        chunks = [b"<html><body>", b"Hello", b"</body></html>"]
        inner = _make_chunked_app(chunks)
        app = JavascriptInjectorMiddleware(inner, ws_url=WS_URL)
        client = TestClient(app)

        response = client.get("/")

        full_body = b"".join(chunks)
        assert response.content.startswith(full_body)
        assert b"websocket-reload" in response.content
