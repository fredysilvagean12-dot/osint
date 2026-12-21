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
import subprocess
import sys

import modal

APP_NAME = "osint-searxng"
SECRET_NAME = "searxng-secrets"

SEARXNG_PORT = 8081
PROXY_PORT = 8080
SETTINGS_PATH = "/etc/searxng/settings.yml"
PROXY_PATH = "/root/searxng_proxy.py"

app = modal.App(APP_NAME)

image = (
    modal.Image.from_registry("searxng/searxng:latest")
    .add_local_file("searxng/settings.yml", SETTINGS_PATH)
    .add_local_file("backend/app/searxng_proxy.py", PROXY_PATH)
)


@app.function(
    image=image,
    secrets=[modal.Secret.from_name(SECRET_NAME)],
    # Serverless: se apaga al quedar inactivo y despierta con la siguiente
    # petición. 5 minutos de gracia evitan cold starts seguidos.
    scaledown_window=300,
    cpu=1.0,
    memory=1024,
)
@modal.web_server(port=PROXY_PORT, startup_timeout=90)
def private_searxng() -> None:
    env = {
        **os.environ,
        # SearXNG solo escucha en loopback: el proxy es la única entrada.
        "GRANIAN_HOST": "127.0.0.1",
        "GRANIAN_PORT": str(SEARXNG_PORT),
        "GRANIAN_ACCESS_LOG": "false",
        "SEARXNG_SECRET": os.environ.get("RASTRO_SEARXNG_SECRET", "rastro-searxng"),
        "SEARXNG_LIMITER": "false",
        "SEARXNG_PUBLIC_INSTANCE": "false",
        # Proxy de autenticación.
        "SEARXNG_UPSTREAM_HOST": "127.0.0.1",
        "SEARXNG_UPSTREAM_PORT": str(SEARXNG_PORT),
        "SEARXNG_PROXY_HOST": "0.0.0.0",
        "SEARXNG_PROXY_PORT": str(PROXY_PORT),
    }

    # Arranca SearXNG (imagen oficial) en segundo plano.
    subprocess.Popen(["/usr/local/searxng/entrypoint.sh"], env=env)

    # El proxy queda en primer plano: si muere, el contenedor se detiene.
    proxy = subprocess.Popen([sys.executable, PROXY_PATH], env=env)
    proxy.wait()
