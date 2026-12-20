from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from .config import Settings

logger = logging.getLogger(__name__)

# Tiempo máximo por subida: los hosts gratuitos pueden tardar más que una
# consulta normal (el cliente httpx compartido usa RASTRO_HTTP_TIMEOUT, 12 s).
UPLOAD_TIMEOUT = 30.0

# Orden de preferencia de los hosts de imágenes. Se mantiene también en
# /api/health para que el frontend sepa qué se intenta.
IMAGE_HOSTS = ("catbox", "tmpfiles", "pomf", "quax", "0x0")


def _filename_for(mime: str) -> str:
    extension = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/gif": "gif",
        "image/bmp": "bmp",
    }.get(mime, "jpg")
    return f"rastro.{extension}"


async def _post(
    http: httpx.AsyncClient,
    url: str,
    *,
    files: dict[str, tuple[str, bytes, str]],
    data: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[str | None, str | None]:
    """Hace el POST multipart y devuelve ``(texto, error)``."""

    try:
        response = await http.post(
            url,
            data=data,
            files=files,
            headers=headers,
            timeout=UPLOAD_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        return None, type(exc).__name__
    if response.status_code != 200:
        return None, f"HTTP {response.status_code}"
    return response.text.strip(), None


def _as_url(text: str | None) -> tuple[str | None, str | None]:
    if not text:
        return None, "respuesta vacía"
    if not text.startswith(("http://", "https://")):
        return None, "respuesta inesperada"
    return text, None


async def _upload_catbox(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> tuple[str | None, str | None]:
    text, error = await _post(
        http,
        settings.catbox_upload_endpoint,
        data={"reqtype": "fileupload"},
        files={"fileToUpload": (filename, image, mime)},
    )
    if error:
        return None, error
    return _as_url(text)


async def _upload_tmpfiles(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> tuple[str | None, str | None]:
    text, error = await _post(
        http,
        settings.tmpfiles_upload_endpoint,
        files={"file": (filename, image, mime)},
    )
    if error:
        return None, error
    try:
        payload: Any = json.loads(text or "{}")
        page_url = payload["data"]["url"]
    except (ValueError, KeyError, TypeError):
        return None, "respuesta inesperada"
    if not isinstance(page_url, str) or not page_url.startswith("http"):
        return None, "respuesta inesperada"
    # tmpfiles devuelve la página del archivo; el enlace directo lleva /dl/.
    return page_url.replace("https://tmpfiles.org/", "https://tmpfiles.org/dl/", 1), None


async def _upload_pomf(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> tuple[str | None, str | None]:
    text, error = await _post(
        http,
        settings.pomf_upload_endpoint,
        files={"files[]": (filename, image, mime)},
    )
    if error:
        return None, error
    return _first_json_url(text)


async def _upload_quax(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> tuple[str | None, str | None]:
    text, error = await _post(
        http,
        settings.quax_upload_endpoint,
        files={"files[]": (filename, image, mime)},
    )
    if error:
        return None, error
    return _first_json_url(text)


def _first_json_url(text: str | None) -> tuple[str | None, str | None]:
    try:
        payload: Any = json.loads(text or "{}")
        url = payload["files"][0]["url"]
    except (ValueError, KeyError, IndexError, TypeError):
        return None, "respuesta inesperada"
    if not isinstance(url, str) or not url.startswith("http"):
        return None, "respuesta inesperada"
    return url, None


async def _upload_0x0(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> tuple[str | None, str | None]:
    text, error = await _post(
        http,
        settings.zeroxzero_upload_endpoint,
        files={"file": (filename, image, mime)},
        headers={"User-Agent": settings.user_agent, "Accept": "text/plain"},
    )
    if error:
        return None, error
    return _as_url(text)


Uploader = Callable[
    [httpx.AsyncClient, Settings, bytes, str, str],
    Awaitable[tuple[str | None, str | None]],
]

_PROVIDERS: tuple[tuple[str, Uploader], ...] = (
    ("catbox", _upload_catbox),
    ("tmpfiles", _upload_tmpfiles),
    ("pomf", _upload_pomf),
    ("quax", _upload_quax),
    ("0x0", _upload_0x0),
)


async def upload_image(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    *,
    mime: str = "image/jpeg",
    attempts: list[dict[str, str]] | None = None,
) -> tuple[str | None, str | None]:
    """Sube la imagen a un host público y devuelve ``(url, host)``.

    Prueba en orden catbox.moe, tmpfiles.org, pomf.lain.la, qu.ax y 0x0.st
    (sin claves, todo multipart con httpx). Si ``attempts`` se pasa, se
    rellena con el resultado de cada intento para diagnosticar desde el SSE.

    Si todos fallan devuelve ``(None, None)`` y la búsqueda continúa con las
    demás fuentes.
    """

    if not image:
        return None, None

    filename = _filename_for(mime)

    for host, provider in _PROVIDERS:
        url, error = await provider(http, settings, image, filename, mime)
        if attempts is not None:
            attempts.append({"host": host, "ok": True} if url else {"host": host, "error": error or "falló"})
        if url:
            return url, host
        logger.info("Subida a %s falló: %s", host, error)

    return None, None
