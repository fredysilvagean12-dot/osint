"""Despliegue del backend OSINT (Rastro) en Modal.

Expone la API FastAPI de ``backend/`` como un endpoint web público
(``https://<workspace>--osint-backend-fastapi-app.modal.run``).

Uso local::

    modal deploy modal_app.py

El workflow ``.github/workflows/deploy-modal.yml`` hace lo mismo desde
GitHub Actions usando los secretos ``MODAL_TOKEN_ID``, ``MODAL_TOKEN_SECRET``
y ``SERPAPI_API_KEY``.
"""

from __future__ import annotations

import modal

APP_NAME = "osint-backend"
SECRET_NAME = "osint-secrets"
BACKEND_REMOTE_PATH = "/root/backend"

app = modal.App(APP_NAME)

# Imagen con las dependencias del backend (FastAPI, InsightFace, OpenCV...).
image = (
    modal.Image.debian_slim(python_version="3.11")
    # Librerías de sistema que necesitan OpenCV, NumPy e InsightFace.
    .apt_install("build-essential", "libgl1", "libglib2.0-0")
    .pip_install_from_requirements("backend/requirements.txt")
    .add_local_dir(
        "backend",
        remote_path=BACKEND_REMOTE_PATH,
        ignore=["__pycache__", "*.pyc", ".env", ".pytest_cache"],
        # copy=True permite ejecutar pasos de build después de añadir los
        # archivos locales (Modal exige que add_local_* vaya al final si no).
        copy=True,
    )
    # Pre-descarga el modelo facial buffalo_l durante el build para que el
    # arranque en frío no tenga que bajar ~300 MB en la primera petición.
    .run_commands(
        """
        cd /root/backend && python - <<'PY'
from insightface.app import FaceAnalysis

engine = FaceAnalysis(
    name="buffalo_l",
    allowed_modules=["detection", "recognition"],
    providers=["CPUExecutionProvider"],
)
engine.prepare(ctx_id=-1, det_size=(640, 640))
print("Modelo buffalo_l listo")
PY
        """
    )
)


@app.function(
    image=image,
    secrets=[modal.Secret.from_name(SECRET_NAME)],
    # Las búsquedas con rostro pueden tardar; SSE transmite mientras tanto.
    timeout=600,
    memory=4096,
)
@modal.asgi_app()
def fastapi_app():
    """Devuelve la app ASGI de FastAPI que Modal expone por HTTPS."""

    import sys

    sys.path.insert(0, BACKEND_REMOTE_PATH)

    from app.main import app as web_app

    return web_app
