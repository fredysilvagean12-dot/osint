# ESTADO

## Lo completado

- **Backend desplegado en Modal:** `modal_app.py` sirve la app FastAPI de `backend/` con `@modal.asgi_app()` en
  `https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run`.
  - Imagen `debian_slim` con Python 3.11, dependencias de `backend/requirements.txt`, `libgl1`/`libglib2.0-0`
    y el modelo facial `buffalo_l` pre-descargado durante el build.
  - Secretos de Modal `osint-secrets` (`SERPAPI_API_KEY`, `RASTRO_SERPAPI_KEY`) inyectados por el workflow.
  - Verificado con `curl`: `/` y `/api/health` responden 200; `face_engine: "insightface"` y
    `providers.serpapi_google_lens: true`.
- **Workflow `Deploy to Modal` en verde** (run `50635123393`), con Python 3.11 en la CLI de Modal.
- **Frontend apuntando a Modal:** `index.html` (`<meta name="rastro-api">`) y el respaldo de `js/app.js`
  usan la URL de Modal en lugar de `127.0.0.1:8000`. Se conserva `?rastro-api=http://127.0.0.1:8000`
  para volver al backend local.

## Archivos modificados

- `modal_app.py` — app Modal completa (imagen, secretos, ASGI de FastAPI, buffalo_l pre-descargado).
- `.github/workflows/deploy-modal.yml` — Python 3.11 para la CLI de Modal.
- `index.html` — meta `rastro-api` y nota de privacidad apuntan a Modal.
- `js/app.js` — URL por defecto de `API_BASE` apunta a Modal.
- `README.md` y `ESTADO.md` — documentación de la URL desplegada.

## Siguiente paso exacto

1. Abrir `https://fredysilvagean12-dot.github.io/osint/` y comprobar que la píldora superior dice
   **Conectado** contra el backend de Modal.
2. Hacer una búsqueda real con foto para validar el flujo SSE completo en la nube.
3. Opcional: para usar el backend local, abrir el frontend con `?rastro-api=http://127.0.0.1:8000`.
