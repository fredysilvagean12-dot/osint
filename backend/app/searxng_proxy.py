"""Proxy con autenticación Bearer para la instancia privada de SearXNG.

SearXNG no incluye autenticación propia: este proxy escucha en el puerto que
expone Modal (8080 por defecto) y reenvía únicamente ``/search`` a SearXNG
(127.0.0.1:8081) cuando la petición trae ``Authorization: Bearer <token>``.

Usa solo la biblioteca estándar para no añadir dependencias al contenedor
oficial de SearXNG.
"""

from __future__ import annotations

import hmac
import http.client
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

UPSTREAM_HOST = os.getenv("SEARXNG_UPSTREAM_HOST", "127.0.0.1")
UPSTREAM_PORT = int(os.getenv("SEARXNG_UPSTREAM_PORT", "8081"))
LISTEN_HOST = os.getenv("SEARXNG_PROXY_HOST", "::")
LISTEN_PORT = int(os.getenv("SEARXNG_PROXY_PORT", "8080"))
BEARER_TOKEN = os.getenv("RASTRO_SEARXNG_BEARER_TOKEN", "")

ALLOWED_PATHS = ("/search",)
UPSTREAM_TIMEOUT = 30.0
MAX_BODY_BYTES = 1024 * 1024


class AuthProxyHandler(BaseHTTPRequestHandler):
    """Atiende GET, valida el token y reenvía a SearXNG."""

    server_version = "RastroSearxProxy/1.0"
    protocol_version = "HTTP/1.0"

    def do_GET(self) -> None:  # noqa: N802 (API de http.server)
        if self._is_healthcheck():
            self._respond(200, b'{"status":"ok"}', "application/json")
            return
        if not self._authorized():
            self._respond(401, b'{"detail":"No autorizado"}', "application/json")
            return
        if urlsplit(self.path).path not in ALLOWED_PATHS:
            self._respond(404, b'{"detail":"Ruta no permitida"}', "application/json")
            return
        self._forward()

    def do_HEAD(self) -> None:  # noqa: N802 (API de http.server)
        if self._is_healthcheck():
            self._respond(200, b"", "application/json")
            return
        self._respond(405, '{"detail":"Método no permitido"}'.encode("utf-8"), "application/json")

    def _is_healthcheck(self) -> bool:
        """La raíz responde siempre: es el chequeo de arranque de Modal."""

        return urlsplit(self.path).path == "/"

    def _authorized(self) -> bool:
        if not BEARER_TOKEN:
            return False
        scheme, _, credentials = self.headers.get("Authorization", "").partition(" ")
        return scheme.lower() == "bearer" and hmac.compare_digest(
            credentials.strip(), BEARER_TOKEN
        )

    def _forward(self) -> None:
        connection = http.client.HTTPConnection(
            UPSTREAM_HOST, UPSTREAM_PORT, timeout=UPSTREAM_TIMEOUT
        )
        try:
            connection.request(
                "GET",
                self.path,
                headers={"Accept": self.headers.get("Accept", "application/json")},
            )
            upstream = connection.getresponse()
            status = upstream.status
            content_type = upstream.getheader("Content-Type", "application/json")
            body = upstream.read(MAX_BODY_BYTES)
        except OSError:
            self._respond(502, b'{"detail":"SearXNG no disponible"}', "application/json")
            return
        finally:
            connection.close()
        self._respond(status, body, content_type)

    def _respond(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        """Silencia el log de acceso: los logs se desactivan a propósito."""


class ProxyServer(ThreadingHTTPServer):
    """Servidor dual-stack: Modal puede sondear el puerto por IPv4 o IPv6."""

    address_family = socket.AF_INET6

    def server_bind(self) -> None:
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


def serve() -> None:
    server = ProxyServer((LISTEN_HOST, LISTEN_PORT), AuthProxyHandler)
    server.serve_forever()


if __name__ == "__main__":
    serve()
