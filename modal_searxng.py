"""Instancia privada de SearXNG en Modal para el backend Rastro.

Usa la imagen oficial ``searxng/searxng`` y expone un único puerto público:
SearXNG escucha en ``127.0.0.1:8081`` y un proxy con autenticación Bearer
(``backend/app/searxng_proxy.py``) atiende el puerto 8080 de Modal.

El contenedor escala a cero cuando no hay tráfico (``min_containers=0`` por
defecto) y se mantiene caliente ``scaledown_window`` segundos tras la última
petición, así que no consume crédito mientras está inactivo.

Uso::

    modal deploy modal_searxng.py

El token se lee del secreto de Modal ``searxng-secrets``
(``RASTRO_SEARXNG_BEARER_TOKEN`` y ``RASTRO_SEARXNG_SECRET``).
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

import modal

APP_NAME = "osint-searxng"
SECRET_NAME = "searxng-secrets"

SEARXNG_PORT = 8081
PROXY_PORT = 8080
# Plantilla añadida a la imagen y copia de ejecución con el secreto real.
TEMPLATE_PATH = "/etc/searxng/settings.yml"
SETTINGS_PATH = "/tmp/searxng/settings.yml"
PROXY_PATH = "/root/searxng_proxy.py"
MODAL_ENTRYPOINT_PATH = "/root/modal_entrypoint.sh"
SEARXNG_HOME = "/usr/local/searxng"

app = modal.App(APP_NAME)

image = (
    modal.Image.from_registry("searxng/searxng:latest", add_python="3.12")
    # El ENTRYPOINT original arranca granian y no hace exec "$@", así que el
    # runtime de Modal nunca correría. Este lo reemplaza por uno mínimo.
    .entrypoint(["/bin/sh", MODAL_ENTRYPOINT_PATH])
    # Dependencias que el runtime de Modal importa y la imagen no incluye.
    .pip_install(
        "typing_extensions~=4.6",
        "grpclib>=0.4.7,<0.4.10",
        "protobuf>=4.21.3,<8.0,!=4.24.0",
        "synchronicity~=0.12.7",
        "aiohttp",
        "cbor2",
        "certifi",
        "click~=8.1",
        "rich>=12.0.0",
        "types-certifi",
        "watchfiles",
    )
    .add_local_file("searxng/settings.yml", TEMPLATE_PATH)
    .add_local_file("searxng/modal_entrypoint.sh", MODAL_ENTRYPOINT_PATH)
    .add_local_file("backend/app/searxng_proxy.py", PROXY_PATH)
)


def _wait_for_port(host: str, port: int, timeout: float = 40.0) -> bool:
    """Espera a que SearXNG abra su puerto antes de exponer el proxy."""

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.5)
    return False


@app.function(
    image=image,
    secrets=[modal.Secret.from_name(SECRET_NAME)],
    # Serverless: se apaga al quedar inactivo y despierta con la siguiente
    # petición. 5 minutos de gracia evitan cold starts seguidos.
    scaledown_window=300,
    cpu=1.0,
    memory=1024,
)
@modal.web_server(port=PROXY_PORT, startup_timeout=180)
def private_searxng() -> None:
    secret = os.environ.get("RASTRO_SEARXNG_SECRET") or os.environ["RASTRO_SEARXNG_BEARER_TOKEN"]

    # El YAML gana a las variables de entorno: inyecta el secreto en la copia
    # de ejecución para que SearXNG no arranque con "ultrasecretkey".
    settings_dir = Path(SETTINGS_PATH).parent
    settings_dir.mkdir(parents=True, exist_ok=True)
    template = Path(TEMPLATE_PATH).read_text(encoding="utf-8")
    Path(SETTINGS_PATH).write_text(
        template.replace("ultrasecretkey", secret), encoding="utf-8"
    )

    env = {
        **os.environ,
        "SEARXNG_SETTINGS_PATH": SETTINGS_PATH,
        "SEARXNG_SECRET": secret,
        "SEARXNG_LIMITER": "false",
        "SEARXNG_PUBLIC_INSTANCE": "false",
    }

    # SearXNG en segundo plano, solo en loopback y con argumentos explícitos.
    subprocess.Popen(
        [
            f"{SEARXNG_HOME}/.venv/bin/granian",
            "--interface", "wsgi",
            "--host", "127.0.0.1",
            "--port", str(SEARXNG_PORT),
            "searx.webapp:app",
        ],
        cwd=SEARXNG_HOME,
        env=env,
    )
    ready = _wait_for_port("127.0.0.1", SEARXNG_PORT)
    print(f"SearXNG listo en 127.0.0.1:{SEARXNG_PORT}: {ready}", flush=True)

    # El proxy corre en este mismo proceso: el puerto 8080 queda abierto
    # mientras viva la función.
    sys.path.insert(0, "/root")
    from searxng_proxy import AuthProxyHandler

    server = ThreadingHTTPServer(("0.0.0.0", PROXY_PORT), AuthProxyHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"Proxy SearXNG escuchando en 0.0.0.0:{PROXY_PORT}", flush=True)
    while True:
        time.sleep(3600)
