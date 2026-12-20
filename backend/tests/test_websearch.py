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
