from __future__ import annotations

import asyncio
import ipaddress
import logging
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

logger = logging.getLogger(__name__)


class _OgImageParser(HTMLParser):
    """Extrae ``og:image`` (o ``twitter:image``) del HTML de un perfil."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.image: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.image or tag != "meta":
            return
        attributes = {key.lower(): (value or "") for key, value in attrs}
        key = (attributes.get("property") or attributes.get("name") or "").lower()
        if key in {"og:image", "og:image:url", "twitter:image"}:
            content = attributes.get("content", "").strip()
            if content:
                self.image = content


def extract_og_image(html: str) -> str | None:
    """Devuelve la imagen de vista previa declarada en el HTML, si existe."""

    parser = _OgImageParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return None
    return parser.image

_REDIRECT_CODES = {301, 302, 303, 307, 308}


def sniff_image_mime(data: bytes) -> str | None:
    """Detecta el formato por firma de bytes; no confía en el Content-Type."""

    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:2] == b"BM":
        return "image/bmp"
    return None


async def is_public_host(host: str) -> bool:
    """Resuelve el host y exige que todas sus IPs sean públicas.

    Bloquea localhost, rangos privados, link-local y reservados para reducir
    riesgos de SSRF al descargar imágenes de candidatos.
    """

    if not host:
        return False

    normalized = host.strip().strip("[]").lower()
    if normalized in {"localhost", "localhost.localdomain"} or normalized.endswith(".local"):
        return False

    try:
        infos = await asyncio.get_running_loop().getaddrinfo(normalized, None)
    except OSError:
        return False

    if not infos:
        return False

    for info in infos:
        raw_ip = str(info[4][0]).split("%", 1)[0]
        try:
            address = ipaddress.ip_address(raw_ip)
        except ValueError:
            return False
        if not address.is_global:
            return False

    return True


async def fetch_public_html(
    http: httpx.AsyncClient,
    url: str,
    *,
    max_bytes: int = 262_144,
    user_agent: str,
    max_redirects: int = 2,
) -> str | None:
    """Descarga HTML público con validación anti-SSRF y límite de tamaño."""

    current = url
    headers = {"User-Agent": user_agent, "Accept": "text/html,application/xhtml+xml"}
    allowed = ("text/html", "application/xhtml")

    for _ in range(max_redirects + 1):
        try:
            parts = urlsplit(current)
        except ValueError:
            return None
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return None
        if not await is_public_host(parts.hostname):
            return None

        try:
            async with http.stream("GET", current, headers=headers, follow_redirects=False) as response:
                if response.status_code in _REDIRECT_CODES:
                    location = response.headers.get("location")
                    if not location:
                        return None
                    current = urljoin(current, location)
                    continue
                if response.status_code != 200:
                    return None

                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type and not content_type.startswith(allowed):
                    return None

                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > max_bytes:
                        return None
                    chunks.append(chunk)
                return b"".join(chunks).decode("utf-8", errors="ignore")
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError):
            return None

    return None


async def fetch_public_image(
    http: httpx.AsyncClient,
    url: str,
    *,
    max_bytes: int,
    user_agent: str,
    max_redirects: int = 3,
) -> bytes | None:
    """Descarga una imagen con límite de tamaño y validación anti-SSRF."""

    current = url
    headers = {"User-Agent": user_agent, "Accept": "image/*"}

    for _ in range(max_redirects + 1):
        try:
            parts = urlsplit(current)
        except ValueError:
            return None

        if parts.scheme not in {"http", "https"} or not parts.hostname:
            return None
        if not await is_public_host(parts.hostname):
            logger.info("Imagen remota bloqueada por host no público: %s", parts.hostname)
            return None

        try:
            async with http.stream("GET", current, headers=headers, follow_redirects=False) as response:
                if response.status_code in _REDIRECT_CODES:
                    location = response.headers.get("location")
                    if not location:
                        return None
                    current = urljoin(current, location)
                    continue

                if response.status_code != 200:
                    return None

                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type and not content_type.startswith("image/"):
                    return None

                declared_size = response.headers.get("content-length")
                if declared_size and declared_size.isdigit() and int(declared_size) > max_bytes:
                    return None

                chunks: list[bytes] = []
                total = 0
                async for chunk in response.aiter_bytes(chunk_size=65536):
                    total += len(chunk)
                    if total > max_bytes:
                        return None
                    chunks.append(chunk)

                data = b"".join(chunks)
                if not data or sniff_image_mime(data) is None:
                    return None
                return data
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError):
            return None

    return None
