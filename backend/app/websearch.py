from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

import httpx

from .config import Settings

logger = logging.getLogger(__name__)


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


def parse_duckduckgo_html(html: str) -> list[WebHit]:
    parser = _DuckDuckGoParser()
    parser.feed(html)
    parser.close()

    seen: set[str] = set()
    unique: list[WebHit] = []
    for hit in parser.hits:
        if hit.url in seen:
            continue
        seen.add(hit.url)
        unique.append(hit)
    return unique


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
        if self.settings.offline or not query.strip():
            return []
        limit = limit or self.settings.web_results_per_query

        async with self._semaphore:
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

        seen: set[str] = set()
        results: list[WebHit] = []
        for batch in batches:
            if isinstance(batch, Exception):
                continue
            for hit in batch:
                if hit.url in seen:
                    continue
                seen.add(hit.url)
                results.append(hit)
        return results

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
