from __future__ import annotations

import asyncio

import httpx

from app.config import Settings
from app.websearch import WebSearchService, parse_duckduckgo_html

HTML = """
<html><body>
  <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fperfil%3Fid%3D1">
    Perfil de Ana
  </a>
  <a class="result__snippet">Analista de datos en Lima.</a>
  <a class="result__a" href="https://example.org/nota">Otra nota</a>
  <div class="result__snippet">Sin snippet propio.</div>
  <a class="result__a" href="https://example.org/nota">Duplicada</a>
</body></html>
"""


def test_parse_duckduckgo_html_extrae_y_deduplica():
    hits = parse_duckduckgo_html(HTML)
    assert len(hits) == 2
    assert hits[0].title == "Perfil de Ana"
    assert hits[0].url == "https://example.com/perfil?id=1"
    assert hits[0].snippet == "Analista de datos en Lima."
    assert hits[1].url == "https://example.org/nota"


def test_parse_duckduckgo_html_vacio():
    assert parse_duckduckgo_html("<html><body>sin resultados</body></html>") == []


def test_search_serpapi_parsea_organicos_con_miniatura():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "serpapi.com"
        assert request.url.params["engine"] == "google"
        return httpx.Response(200, json={
            "organic_results": [
                {
                    "title": "Ana en Instagram",
                    "link": "https://instagram.com/ana",
                    "snippet": "Perfil de Ana",
                    "thumbnail": "https://img.example/ana.jpg",
                },
                {"title": "Sin enlace"},
            ]
        })

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = WebSearchService(Settings(serpapi_key="test"), client)
            return await service.search_serpapi('"Ana" site:instagram.com')

    hits = asyncio.run(run())
    assert len(hits) == 1
    assert hits[0].engine == "serpapi"
    assert hits[0].thumbnail == "https://img.example/ana.jpg"


def test_search_serpapi_sin_clave_devuelve_vacio():
    async def run():
        async with httpx.AsyncClient() as client:
            service = WebSearchService(Settings(serpapi_key=None), client)
            return await service.search_serpapi('"Ana" site:instagram.com')

    assert asyncio.run(run()) == []


def test_search_searxng_rota_ante_429_y_403():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        calls.append(host)
        if host == "s1.example":
            return httpx.Response(429)
        if host == "s2.example":
            return httpx.Response(403)
        assert request.url.params["format"] == "json"
        return httpx.Response(200, json={
            "results": [
                {
                    "title": "Ana en GitHub",
                    "url": "https://github.com/ana",
                    "content": "Perfil de Ana",
                    "img_src": "https://img.example/ana.jpg",
                },
                {"title": "Sin URL"},
            ]
        })

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = WebSearchService(
                Settings(
                    enable_searxng=True,
                    searxng_urls=("https://s1.example", "https://s2.example", "https://s3.example"),
                ),
                client,
            )
            return await service._search_searxng("Ana", 5)

    hits = asyncio.run(run())
    assert calls == ["s1.example", "s2.example", "s3.example"]
    assert len(hits) == 1
    assert hits[0].engine == "searxng"
    assert hits[0].url == "https://github.com/ana"
    assert hits[0].snippet == "Perfil de Ana"
    assert hits[0].thumbnail == "https://img.example/ana.jpg"


def test_search_searxng_envia_token_bearer():
    auth_headers: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        auth_headers.append(request.headers.get("Authorization"))
        return httpx.Response(200, json={"results": [
            {"title": "Ana", "url": "https://example.com/ana", "content": "Perfil"},
        ]})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = WebSearchService(
                Settings(
                    enable_searxng=True,
                    searxng_urls=("https://s1.example",),
                    searxng_bearer_token="token-secreto",
                ),
                client,
            )
            return await service._search_searxng("Ana", 3)

    hits = asyncio.run(run())
    assert auth_headers == ["Bearer token-secreto"]
    assert len(hits) == 1


def test_search_searxng_deshabilitado_no_consulta_instancias():
    hosts: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        if request.url.host == "html.duckduckgo.com":
            return httpx.Response(200, text=HTML)
        return httpx.Response(200, json={"results": []})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = WebSearchService(
                Settings(enable_searxng=False, searxng_urls=("https://s1.example",)),
                client,
            )
            return await service.search("Ana")

    hits = asyncio.run(run())
    assert "s1.example" not in hosts
    assert hits  # DuckDuckGo sigue respondiendo


def test_search_en_paralelo_deduplica_urls():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "html.duckduckgo.com":
            return httpx.Response(200, text=HTML)
        return httpx.Response(200, json={
            "results": [
                {"title": "Perfil de Ana", "url": "https://example.com/perfil?id=1", "content": "Repetida"},
                {"title": "Extra", "url": "https://extra.example/x", "content": "Nueva"},
            ]
        })

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            service = WebSearchService(
                Settings(enable_searxng=True, searxng_urls=("https://s1.example",)),
                client,
            )
            return await service.search("Ana")

    hits = asyncio.run(run())
    urls = [hit.url for hit in hits]
    assert urls.count("https://example.com/perfil?id=1") == 1
    assert "https://extra.example/x" in urls
    assert {hit.engine for hit in hits} == {"duckduckgo", "searxng"}
