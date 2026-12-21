from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

import httpx

from .config import Settings

logger = logging.getLogger(__name__)

# Presupuesto total y por intento de la capa SearXNG: una instancia lenta no
# debe retrasar al proveedor principal ni agotar el timeout del módulo.
SEARXNG_BUDGET_SECONDS = 15.0
SEARXNG_ATTEMPT_SECONDS = 8.0


@dataclass(slots=True)
class WebHit:
    title: str
    url: str
    snippet: str = ""
    engine: str = "duckduckgo"
    thumbnail: str | None = None


def _squash(parts: list[str]) -> str:
    return " ".join("".join(parts).split())


def _clean_ddg_url(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        href = f"https:{href}"
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [None])[0]
        return target or href
    return href


class _DuckDuckGoParser(HTMLParser):
    """Extrae título, URL y snippet del HTML público de DuckDuckGo."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hits: list[WebHit] = []
        self._current: dict[str, str] | None = None
        self._capture: str | None = None
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = set((attributes.get("class") or "").split())

        if tag == "a" and "result__a" in classes:
            self._flush()
            self._current = {
                "title": "",
                "url": _clean_ddg_url(attributes.get("href") or ""),
                "snippet": "",
            }
            self._capture = "title"
            self._buffer = []
        elif "result__snippet" in classes and self._current is not None:
            self._capture = "snippet"
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._capture:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._capture == "title" and tag == "a" and self._current is not None:
            self._current["title"] = _squash(self._buffer)
            self._capture = None
            self._buffer = []
        elif self._capture == "snippet" and tag in {"a", "div", "span"} and self._current is not None:
            self._current["snippet"] = _squash(self._buffer)
            self._capture = None
            self._buffer = []

    def close(self) -> None:
        super().close()
        self._flush()

    def _flush(self) -> None:
        if self._current and self._current.get("url") and self._current.get("title"):
            self.hits.append(WebHit(
                title=self._current["title"],
                url=self._current["url"],
                snippet=self._current.get("snippet", ""),
                engine="duckduckgo",
            ))
        self._current = None


def dedupe_hits(hits: list[WebHit]) -> list[WebHit]:
    """Elimina URLs repetidas conservando el primer resultado."""

    seen: set[str] = set()
    unique: list[WebHit] = []
    for hit in hits:
        if not hit.url or hit.url in seen:
            continue
        seen.add(hit.url)
        unique.append(hit)
    return unique


def parse_duckduckgo_html(html: str) -> list[WebHit]:
    parser = _DuckDuckGoParser()
    parser.feed(html)
    parser.close()
    return dedupe_hits(parser.hits)


class WebSearchService:
    """Búsqueda web abierta con Serper.dev si hay clave o DuckDuckGo si no.

    Respeta un semáforo global para no saturar fuentes públicas y devolver []
    ante bloqueos, errores de red o falta de resultados.
    """

    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self.settings = settings
        self.http = http
        self._semaphore = asyncio.Semaphore(max(1, settings.web_concurrency))

    async def search(self, query: str, limit: int | None = None) -> list[WebHit]:
        """Busca en los proveedores activos en paralelo y deduplica por URL.

        El proveedor principal (Serper si hay clave; DuckDuckGo HTML si no) y la
        capa SearXNG (si está habilitada) corren concurrentemente. Si uno falla,
        los resultados del otro se conservan.
        """

        if self.settings.offline or not query.strip():
            return []
        limit = limit or self.settings.web_results_per_query

        providers = [self._search_primary(query, limit)]
        if self.settings.enable_searxng and self.settings.searxng_urls:
            providers.append(self._search_searxng(query, limit))

        async with self._semaphore:
            batches = await asyncio.gather(*providers, return_exceptions=True)

        hits: list[WebHit] = []
        for batch in batches:
            if isinstance(batch, Exception):
                logger.info("Buscador web falló para %r: %s", query, type(batch).__name__)
                continue
            hits.extend(batch)
        return dedupe_hits(hits)

    async def _search_primary(self, query: str, limit: int) -> list[WebHit]:
        """Serper si hay clave; si no, DuckDuckGo HTML."""

        try:
            if self.settings.serper_api_key:
                return await self._search_serper(query, limit)
            return await self._search_duckduckgo(query, limit)
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError):
            logger.info("Búsqueda web sin resultados para %r", query)
            return []

    async def search_serpapi(self, query: str, limit: int | None = None) -> list[WebHit]:
        """Búsqueda dirigida en Google vía SerpApi (incluye miniaturas).

        Se usa para dorks de redes sociales cuando hay ``RASTRO_SERPAPI_KEY``.
        Sin clave (o si SerpApi falla) devuelve ``[]`` y el módulo cae a la
        búsqueda web normal.
        """

        if self.settings.offline or not self.settings.serpapi_key or not query.strip():
            return []
        limit = limit or self.settings.web_results_per_query

        async with self._semaphore:
            try:
                response = await self.http.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google",
                        "q": query,
                        "num": limit,
                        "api_key": self.settings.serpapi_key,
                    },
                )
            except (httpx.HTTPError, asyncio.TimeoutError):
                logger.info("SerpApi sin respuesta para %r", query)
                return []

        if response.status_code != 200:
            return []
        try:
            payload = response.json()
        except ValueError:
            return []
        if payload.get("error"):
            logger.info("SerpApi devolvió error para %r: %s", query, payload["error"])
            return []

        hits: list[WebHit] = []
        for item in (payload.get("organic_results") or [])[:limit]:
            link = item.get("link")
            if not link:
                continue
            hits.append(WebHit(
                title=item.get("title") or "",
                url=link,
                snippet=item.get("snippet") or "",
                engine="serpapi",
                thumbnail=item.get("thumbnail"),
            ))
        return hits

    async def search_many(self, queries: list[str], limit: int | None = None) -> list[WebHit]:
        if not queries:
            return []
        batches = await asyncio.gather(
            *(self.search(query, limit) for query in queries),
            return_exceptions=True,
        )

        results: list[WebHit] = []
        for batch in batches:
            if isinstance(batch, Exception):
                continue
            results.extend(batch)
        return dedupe_hits(results)

    async def _search_searxng(self, query: str, limit: int) -> list[WebHit]:
        """Consulta las instancias SearXNG en orden, rotando si una falla.

        Muchas instancias públicas responden 429/403 o tienen deshabilitado
        ``format=json``; en ese caso se prueba la siguiente URL. El tiempo total
        está acotado para no retrasar al proveedor principal.
        """

        loop = asyncio.get_running_loop()
        deadline = loop.time() + SEARXNG_BUDGET_SECONDS

        for base in self.settings.searxng_urls:
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            try:
                headers = {
                    "User-Agent": self.settings.user_agent,
                    "Accept": "application/json",
                }
                if self.settings.searxng_bearer_token:
                    headers["Authorization"] = f"Bearer {self.settings.searxng_bearer_token}"
                response = await asyncio.wait_for(
                    self.http.get(
                        f"{base.rstrip('/')}/search",
                        params={"q": query, "format": "json"},
                        headers=headers,
                    ),
                    timeout=min(remaining, SEARXNG_ATTEMPT_SECONDS),
                )
            except (httpx.HTTPError, asyncio.TimeoutError):
                logger.info("SearXNG sin respuesta en %s", base)
                continue

            if response.status_code != 200:
                logger.info("SearXNG %s respondió %s", base, response.status_code)
                continue
            try:
                payload = response.json()
            except ValueError:
                logger.info("SearXNG %s no devolvió JSON", base)
                continue

            items = payload.get("results") if isinstance(payload, dict) else None
            hits: list[WebHit] = []
            for item in (items or [])[:limit]:
                if not isinstance(item, dict) or not item.get("url"):
                    continue
                hits.append(WebHit(
                    title=item.get("title") or "",
                    url=item["url"],
                    snippet=item.get("content") or "",
                    engine="searxng",
                    thumbnail=item.get("img_src") or item.get("thumbnail"),
                ))
            if hits:
                return hits

        return []

    async def _search_serper(self, query: str, limit: int) -> list[WebHit]:
        response = await self.http.post(
            "https://google.serper.dev/search",
            headers={
                "X-API-KEY": self.settings.serper_api_key or "",
                "Content-Type": "application/json",
            },
            json={"q": query, "num": limit},
        )
        if response.status_code != 200:
            return []
        payload = response.json()
        return [
            WebHit(
                title=item.get("title") or "",
                url=item.get("link") or "",
                snippet=item.get("snippet") or "",
                engine="serper",
            )
            for item in payload.get("organic", [])[:limit]
            if item.get("link")
        ]

    async def _search_duckduckgo(self, query: str, limit: int) -> list[WebHit]:
        response = await self.http.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={
                "User-Agent": self.settings.user_agent,
                "Accept-Language": "es-PE,es;q=0.9,en;q=0.6",
            },
        )
        if response.status_code != 200:
            return []
        text = response.text
        if "anomaly" in text.lower() and "result__a" not in text:
            return []
        return parse_duckduckgo_html(text)[:limit]
