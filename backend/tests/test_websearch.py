from __future__ import annotations

from app.websearch import parse_duckduckgo_html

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
