from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Protocol
from urllib.parse import urljoin, urlparse

from ..models import Candidate, ModuleOutcome
from ..uploader import upload_image
from .base import BaseModule, SearchContext, dedupe_candidates

logger = logging.getLogger(__name__)


class ReverseImageProvider(Protocol):
    name: str

    async def search(self, context: SearchContext) -> list[Candidate]:
        ...


def parse_serpapi_lens(payload: dict[str, Any], limit: int = 6) -> list[Candidate]:
    """Convierte `visual_matches` de SerpApi Google Lens en candidatos."""

    candidates: list[Candidate] = []
    for item in (payload.get("visual_matches") or [])[:limit]:
        link = item.get("link")
        if not link:
            continue
        candidates.append(Candidate(
            source="reverse_image",
            platform=item.get("source") or "Google Lens",
            title=item.get("title") or "Coincidencia visual",
            url=link,
            snippet=item.get("snippet") or "",
            image_url=item.get("thumbnail") or item.get("image"),
            matched_clues={"imagen"},
            metadata={"provider": "google_lens"},
        ))
    return candidates


def find_yandex_result_url(payload: Any) -> str | None:
    """Busca de forma tolerante una URL de resultados en la respuesta de Yandex."""

    stack = [payload]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            params = node.get("params")
            if isinstance(params, dict) and isinstance(params.get("url"), str):
                return params["url"]
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return None


class GoogleLensProvider:
    """Adaptador para Google Lens vía SerpApi.

    Requiere `RASTRO_SERPAPI_KEY` y una URL pública de la imagen: se usa la
    enviada en la petición (`public_image_url`) o la que el módulo obtiene
    subiendo la imagen temporalmente a catbox.moe (o 0x0.st como respaldo),
    porque el endpoint de Lens recibe una URL, no bytes.
    """

    name = "google_lens"

    async def search(self, context: SearchContext) -> list[Candidate]:
        settings = context.settings
        image_url = context.query.public_image_url
        if settings.offline or not settings.serpapi_key or not image_url:
            return []
        if urlparse(image_url).scheme not in {"http", "https"}:
            return []

        response = await context.http.get(
            settings.google_lens_endpoint,
            params={
                "engine": "google_lens",
                "url": image_url,
                "api_key": settings.serpapi_key,
            },
        )
        if response.status_code != 200:
            logger.info("Google Lens respondió %s", response.status_code)
            return []
        payload = response.json()
        return parse_serpapi_lens(payload)


class YandexImagesProvider:
    """Adaptador para Yandex Images.

    Dos modos:
    1. API configurada (`RASTRO_YANDEX_IMAGES_API_URL` + `RASTRO_YANDEX_API_KEY`).
    2. Carga directa al endpoint público de Yandex, desactivada por defecto
       porque envía la imagen a un tercero (`RASTRO_ENABLE_YANDEX_UPLOAD=true`).
    """

    name = "yandex"

    async def search(self, context: SearchContext) -> list[Candidate]:
        if context.settings.offline:
            return []
        if context.settings.yandex_images_api_url and context.settings.yandex_api_key:
            return await self._search_api(context)
        if context.settings.enable_yandex_upload:
            return await self._search_upload(context)
        return []

    async def _search_api(self, context: SearchContext) -> list[Candidate]:
        settings = context.settings
        response = await context.http.post(
            settings.yandex_images_api_url or "",
            headers={"Authorization": f"Api-Key {settings.yandex_api_key}"},
            files={"upfile": ("image", context.image, context.image_mime)},
            data={"rpt": "imageview", "format": "json"},
        )
        if response.status_code != 200:
            return []

        payload = response.json()
        items = payload.get("results") or payload.get("sites") or payload.get("items") or []
        candidates: list[Candidate] = []
        for item in items[:6]:
            if not isinstance(item, dict):
                continue
            link = item.get("url") or item.get("link")
            if not link:
                continue
            candidates.append(Candidate(
                source="reverse_image",
                platform=item.get("title") or item.get("source") or "Yandex Images",
                title=item.get("title") or "Coincidencia visual",
                url=link,
                snippet=item.get("snippet") or "",
                image_url=item.get("image_url") or item.get("thumbnail"),
                matched_clues={"imagen"},
                metadata={"provider": "yandex_api"},
            ))
        return candidates

    async def _search_upload(self, context: SearchContext) -> list[Candidate]:
        request_payload = json.dumps(
            {"blocks": [{"block": "b-page_type_search-by-image__link"}]},
            separators=(",", ":"),
        )
        response = await context.http.post(
            "https://yandex.com/images/search",
            params={"rpt": "imageview", "format": "json", "request": request_payload},
            files={"upfile": ("image", context.image, context.image_mime)},
            headers={"User-Agent": context.settings.user_agent},
        )
        if response.status_code != 200:
            return []

        try:
            payload = response.json()
        except ValueError:
            return []

        result_url = find_yandex_result_url(payload)
        if not result_url:
            return []

        return [Candidate(
            source="reverse_image",
            platform="Yandex Images",
            title="Resultados de búsqueda visual",
            url=urljoin("https://yandex.com", result_url),
            snippet="Página de coincidencias visuales generada por Yandex.",
            matched_clues={"imagen"},
            metadata={"provider": "yandex_upload"},
        )]


class ReverseImageModule(BaseModule):
    id = "reverse_image"
    label = "Búsqueda inversa de imagen"

    def __init__(self, providers: list[ReverseImageProvider] | None = None) -> None:
        self.providers = providers or [GoogleLensProvider(), YandexImagesProvider()]

    async def run(self, context: SearchContext) -> ModuleOutcome:
        image_host: str | None = None
        upload_attempts: list[dict[str, str]] = []
        face_cropped = False
        if not context.query.public_image_url and context.image and not context.settings.offline:
            upload_bytes = context.image
            upload_mime = context.image_mime or "image/jpeg"
            # Recorta el rostro principal con margen amplio (incluye pelo y
            # hombros) para que Google Lens tenga contexto suficiente.
            face_crop = context.face.crop_face(context.image)
            if face_crop is not None:
                upload_bytes = face_crop
                upload_mime = "image/jpeg"
                face_cropped = True
            else:
                logger.info("No se detectó rostro; se sube la imagen completa")
            public_url, image_host = await upload_image(
                context.http,
                context.settings,
                upload_bytes,
                mime=upload_mime,
                attempts=upload_attempts,
            )
            if public_url:
                context.query.public_image_url = public_url

        outcomes = await asyncio.gather(
            *(provider.search(context) for provider in self.providers),
            return_exceptions=True,
        )

        candidates: list[Candidate] = []
        active: list[str] = []
        for provider, outcome in zip(self.providers, outcomes):
            if isinstance(outcome, Exception):
                logger.info("Proveedor %s falló: %s", provider.name, type(outcome).__name__)
                continue
            if outcome:
                active.append(provider.name)
            candidates.extend(outcome)

        return ModuleOutcome(
            candidates=dedupe_candidates(candidates)[:8],
            meta={
                "providers": [provider.name for provider in self.providers],
                "active": active,
                "image_host": image_host,
                "has_public_image_url": bool(context.query.public_image_url),
                "face_cropped": face_cropped,
                "upload_attempts": upload_attempts,
            },
        )
