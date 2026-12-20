from __future__ import annotations

import asyncio

import httpx

from app.config import Settings
from app.uploader import upload_image

PNG_BYTES = b"\x89PNG\r\n\x1a\nfake-image"


def run_upload(handler: httpx.MockTransport, attempts: list[dict[str, str]] | None = None) -> tuple[str | None, str | None]:
    async def run() -> tuple[str | None, str | None]:
        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as client:
            return await upload_image(
                client,
                Settings(),
                PNG_BYTES,
                mime="image/png",
                attempts=attempts,
            )

    return asyncio.run(run())


def test_upload_prefers_catbox():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "catbox.moe"
        body = request.content
        assert b"fileupload" in body
        return httpx.Response(200, text="https://files.catbox.moe/abc.png")

    assert run_upload(handler) == ("https://files.catbox.moe/abc.png", "catbox")


def test_upload_falls_back_to_tmpfiles_with_direct_url():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "catbox.moe":
            return httpx.Response(500)
        assert request.url.host == "tmpfiles.org"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"url": "https://tmpfiles.org/123/rastro.png"}},
        )

    assert run_upload(handler) == ("https://tmpfiles.org/dl/123/rastro.png", "tmpfiles")


def test_upload_falls_back_to_pomf():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host in {"catbox.moe", "tmpfiles.org"}:
            return httpx.Response(503)
        assert request.url.host == "pomf.lain.la"
        return httpx.Response(200, json={"files": [{"url": "https://pomf2.lain.la/f/abc.png"}]})

    assert run_upload(handler) == ("https://pomf2.lain.la/f/abc.png", "pomf")


def test_upload_falls_back_to_quax():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host in {"catbox.moe", "tmpfiles.org", "pomf.lain.la"}:
            return httpx.Response(503)
        assert request.url.host == "qu.ax"
        return httpx.Response(200, json={"files": [{"url": "https://qu.ax/abc"}], "success": True})

    assert run_upload(handler) == ("https://qu.ax/abc", "quax")


def test_upload_falls_back_to_0x0_last():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "0x0.st":
            return httpx.Response(200, text="https://0x0.st/abc.png")
        return httpx.Response(503)

    assert run_upload(handler) == ("https://0x0.st/abc.png", "0x0")


def test_upload_records_attempts_and_returns_none_when_all_hosts_fail():
    attempts: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    assert run_upload(handler, attempts) == (None, None)
    assert [item["host"] for item in attempts] == ["catbox", "tmpfiles", "pomf", "quax", "0x0"]
    assert all(item.get("error") == "HTTP 503" for item in attempts)
