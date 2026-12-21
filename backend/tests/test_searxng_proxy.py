from __future__ import annotations

import http.client
import json
import socket
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app import searxng_proxy

TOKEN = "token-de-prueba"


class _UpstreamHandler(BaseHTTPRequestHandler):
    paths: list[str] = []

    def do_GET(self) -> None:  # noqa: N802 (API de http.server)
        type(self).paths.append(self.path)
        body = json.dumps({
            "query": "hola",
            "results": [{"title": "Ana", "url": "https://example.com/ana"}],
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        pass


@pytest.fixture()
def servers(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[int, int]]:
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), _UpstreamHandler)
    proxy = ThreadingHTTPServer(("127.0.0.1", 0), searxng_proxy.AuthProxyHandler)

    monkeypatch.setattr(searxng_proxy, "UPSTREAM_HOST", "127.0.0.1")
    monkeypatch.setattr(searxng_proxy, "UPSTREAM_PORT", upstream.server_address[1])
    monkeypatch.setattr(searxng_proxy, "BEARER_TOKEN", TOKEN)
    _UpstreamHandler.paths = []

    for server in (upstream, proxy):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield upstream.server_address[1], proxy.server_address[1]
    finally:
        for server in (upstream, proxy):
            server.shutdown()
            server.server_close()


def _get(
    port: int, path: str, token: str | None = None, method: str = "GET"
) -> tuple[int, bytes, str | None]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    connection.request(method, path, headers=headers)
    response = connection.getresponse()
    body = response.read()
    content_type = response.getheader("Content-Type")
    connection.close()
    return response.status, body, content_type


def test_rechaza_sin_token(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, _, _ = _get(proxy_port, "/search?q=hola&format=json")
    assert status == 401
    assert _UpstreamHandler.paths == []


def test_raiz_responde_sin_token(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, body, _ = _get(proxy_port, "/")
    assert status == 200
    assert json.loads(body)["status"] == "ok"
    assert _UpstreamHandler.paths == []


def test_head_raiz_responde_sin_token(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, body, _ = _get(proxy_port, "/", method="HEAD")
    assert status == 200
    assert body == b""
    assert _UpstreamHandler.paths == []


def test_rechaza_token_invalido(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, _, _ = _get(proxy_port, "/search?q=hola&format=json", token="otro")
    assert status == 401
    assert _UpstreamHandler.paths == []


def test_reenvia_search_con_token(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, body, content_type = _get(
        proxy_port, "/search?q=hola&format=json", token=TOKEN
    )
    assert status == 200
    assert content_type == "application/json"
    assert json.loads(body)["results"][0]["url"] == "https://example.com/ana"
    assert _UpstreamHandler.paths == ["/search?q=hola&format=json"]


def test_ruta_no_permitida(servers: tuple[int, int]) -> None:
    _, proxy_port = servers
    status, _, _ = _get(proxy_port, "/otra", token=TOKEN)
    assert status == 404
    assert _UpstreamHandler.paths == []


def test_upstream_caido_devuelve_502(
    servers: tuple[int, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, proxy_port = servers
    closed = socket.socket()
    closed.bind(("127.0.0.1", 0))
    closed_port = closed.getsockname()[1]
    closed.close()
    monkeypatch.setattr(searxng_proxy, "UPSTREAM_PORT", closed_port)

    status, _, _ = _get(proxy_port, "/search?q=hola&format=json", token=TOKEN)
    assert status == 502
