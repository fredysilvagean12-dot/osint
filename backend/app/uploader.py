from __future__ import annotations

import logging

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


def _filename_for(mime: str) -> str:
    extension = {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/gif": "gif",
        "image/bmp": "bmp",
    }.get(mime, "jpg")
    return f"rastro.{extension}"


async def _upload_catbox(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> str | None:
    try:
        response = await http.post(
            settings.catbox_upload_endpoint,
            data={"reqtype": "fileupload"},
            files={"fileToUpload": (filename, image, mime)},
        )
    except httpx.HTTPError as exc:
        logger.info("Catbox falló: %s", type(exc).__name__)
        return None

    if response.status_code != 200:
        logger.info("Catbox respondió %s", response.status_code)
        return None

    url = response.text.strip()
    if not url.startswith(("http://", "https://")):
        logger.info("Catbox devolvió una respuesta inesperada")
        return None
    return url


async def _upload_0x0(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    filename: str,
    mime: str,
) -> str | None:
    try:
        response = await http.post(
            settings.zeroxzero_upload_endpoint,
            files={"file": (filename, image, mime)},
            headers={
                "User-Agent": settings.user_agent,
                "Accept": "text/plain",
            },
        )
    except httpx.HTTPError as exc:
        logger.info("0x0.st falló: %s", type(exc).__name__)
        return None

    if response.status_code != 200:
        logger.info("0x0.st respondió %s", response.status_code)
        return None

    url = response.text.strip()
    if not url.startswith(("http://", "https://")):
        logger.info("0x0.st devolvió una respuesta inesperada")
        return None
    return url


async def upload_image(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    *,
    mime: str = "image/jpeg",
) -> tuple[str | None, str | None]:
    """Sube la imagen a un host público y devuelve ``(url, host)``.

    Orden de preferencia:
    1. catbox.moe (sin clave, multipart).
    2. 0x0.st como respaldo (sin clave, multipart).

    Si ambos fallan devuelve ``(None, None)`` y la búsqueda continúa con las
    demás fuentes. No se añaden dependencias: todo usa el cliente httpx.
    """

    if not image:
        return None, None

    filename = _filename_for(mime)

    url = await _upload_catbox(http, settings, image, filename, mime)
    if url:
        return url, "catbox"

    url = await _upload_0x0(http, settings, image, filename, mime)
    if url:
        return url, "0x0"

    return None, None
