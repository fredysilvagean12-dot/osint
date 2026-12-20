from __future__ import annotations

import base64
import logging

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


async def upload_image_to_imgbb(
    http: httpx.AsyncClient,
    settings: Settings,
    image: bytes,
    *,
    name: str = "rastro",
) -> str | None:
    """Sube la imagen a ImgBB y devuelve una URL pública temporal.

    ImgBB recibe la clave por query string y la imagen en base64 dentro del
    campo `image`. Se reutiliza el cliente HTTP compartido, así que no hace
    falta ninguna dependencia extra (compatible con Termux).
    """

    if not settings.imgbb_api_key or not image:
        return None

    payload = {
        "image": base64.b64encode(image).decode("ascii"),
        "name": name,
    }
    try:
        response = await http.post(
            settings.imgbb_upload_endpoint,
            params={"key": settings.imgbb_api_key},
            data=payload,
        )
    except httpx.HTTPError as exc:
        logger.info("No se pudo subir la imagen a ImgBB: %s", type(exc).__name__)
        return None

    if response.status_code != 200:
        logger.info("ImgBB respondió %s", response.status_code)
        return None

    try:
        data = response.json().get("data") or {}
    except ValueError:
        return None

    url = data.get("url") or data.get("display_url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return None
    return url
