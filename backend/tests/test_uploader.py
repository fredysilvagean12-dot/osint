from __future__ import annotations

import asyncio

import httpx

from app.config import Settings
from app.uploader import upload_image

PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-image"


def run_upload(handler: httpx.MockTransport) -> tuple[str | None, str | None]:
    async def run() -> tuple[str | None, str | None]:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await upload_image(client, Settings(), PNG_BYTES, mime="image/png")

    return asyncio.run(run())


def test_upload_prefers_catbox():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "catbox.moe"
        body = request.content
        assert b"fileupload" in body
        return httpx.Response(200, text="https://files.catbox.moe/abc.png")

    assert run_upload(handler) == ("https://files.catbox.moe/abc.png", "catbox")


def test_upload_falls_back_to_0x0():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "catbox.moe":
            return httpx.Response(500)
        assert request.url.host == "0x0.st"
        return httpx.Response(200, text="https://0x0.st/abc.png")

    assert run_upload(handler) == ("https://0x0.st/abc.png", "0x0")


def test_upload_returns_none_when_all_hosts_fail():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    assert run_upload(handler) == (None, None)
