from __future__ import annotations

import asyncio

import httpx

from app.config import Settings
from app.uploader import upload_image_to_imgbb

PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-image"


def test_upload_image_to_imgbb_returns_public_url():
    captured: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["key"] = request.url.params.get("key", "")
        captured["body"] = request.content.decode("utf-8", "ignore")
        return httpx.Response(200, json={"data": {"url": "https://i.ibb.co/abc/foto.png"}})

    async def run() -> str | None:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await upload_image_to_imgbb(client, Settings(imgbb_api_key="demo-key"), PNG_BYTES)

    url = asyncio.run(run())
    assert url == "https://i.ibb.co/abc/foto.png"
    assert captured["key"] == "demo-key"
    assert "image=" in captured["body"]


def test_upload_image_without_key_is_skipped():
    async def run() -> str | None:
        async with httpx.AsyncClient() as client:
            return await upload_image_to_imgbb(client, Settings(), PNG_BYTES)

    assert asyncio.run(run()) is None
