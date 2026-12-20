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


def image_response(request: httpx.Request) -> httpx.Response:
    """Respuesta de verificación: la URL sirve un PNG."""

    assert request.method == "GET"
    return httpx.Response(200, headers={"content-type": "image/png"}, content=b"\x89PNG")


def test_upload_prefers_catbox():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return image_response(request)
        assert request.url.host == "catbox.moe"
        assert b"fileupload" in request.content
        return httpx.Response(200, text="https://files.catbox.moe/abc.png")

    assert run_upload(handler) == ("https://files.catbox.moe/abc.png", "catbox")


def test_upload_falls_back_to_pomf():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return image_response(request)
        if request.url.host == "catbox.moe":
            return httpx.Response(412)
        assert request.url.host == "pomf.lain.la"
        return httpx.Response(200, json={"files": [{"url": "https://pomf2.lain.la/f/abc.png"}]})

    assert run_upload(handler) == ("https://pomf2.lain.la/f/abc.png", "pomf")


def test_upload_falls_back_to_quax():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return image_response(request)
        if request.url.host in {"catbox.moe", "pomf.lain.la"}:
            return httpx.Response(503)
        assert request.url.host == "qu.ax"
        return httpx.Response(200, json={"files": [{"url": "https://qu.ax/abc"}], "success": True})

    assert run_upload(handler) == ("https://qu.ax/abc", "quax")


def test_upload_falls_back_to_tmpfiles_with_direct_url():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            # La verificación debe pedir el enlace directo /dl/, no la página.
            assert request.url.path.startswith("/dl/")
            return image_response(request)
        if request.url.host in {"catbox.moe", "pomf.lain.la", "qu.ax"}:
            return httpx.Response(503)
        assert request.url.host == "tmpfiles.org"
        return httpx.Response(
            200,
            json={"status": "success", "data": {"url": "https://tmpfiles.org/123/rastro.png"}},
        )

    assert run_upload(handler) == ("https://tmpfiles.org/dl/123/rastro.png", "tmpfiles")


def test_upload_falls_back_to_0x0_last():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return image_response(request)
        if request.url.host == "0x0.st":
            return httpx.Response(200, text="https://0x0.st/abc.png")
        return httpx.Response(503)

    assert run_upload(handler) == ("https://0x0.st/abc.png", "0x0")


def test_upload_discards_urls_that_do_not_serve_an_image():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            # tmpfiles.org redirige a una página HTML: no sirve para Lens.
            return httpx.Response(200, headers={"content-type": "text/html"})
        return httpx.Response(200, text="https://files.example.com/abc.png")

    attempts: list[dict[str, str]] = []
    assert run_upload(handler, attempts) == (None, None)
    assert len(attempts) == 5
    assert all(item.get("error") for item in attempts)
    # catbox y 0x0 devuelven texto con URL: se descartan tras la verificación.
    assert sum("no sirve imagen" in item["error"] for item in attempts) == 2


def test_upload_records_attempts_and_returns_none_when_all_hosts_fail():
    attempts: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    assert run_upload(handler, attempts) == (None, None)
    assert [item["host"] for item in attempts] == ["catbox", "pomf", "quax", "tmpfiles", "0x0"]
    assert all(item.get("error") == "HTTP 503" for item in attempts)
