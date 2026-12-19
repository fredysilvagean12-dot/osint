# ESTADO

## Lo completado

- **Frontend Rastro** terminado: layout 40/60 responsive, carga de foto con vista previa y arrastre, nombre/alias, acordeón de pistas, progreso de 5 motores, síntesis de hallazgos y tarjetas ordenadas con insignias verdes.
- **Backend FastAPI** terminado: endpoint SSE `POST /api/search/stream`, salud en `/api/health`, CORS, límites de imagen, validación por firma de bytes y cancelación limpia.
- **Cinco módulos async en paralelo:** búsqueda inversa (Google Lens/Yandex), nombre/alias en redes, correo y alias, teléfono y web abierta/registros públicos.
- **Pipeline facial:** InsightFace + OpenCV con comparación coseno, fallback a detección OpenCV y modo degradado sin dependencias ML. Descarga de imágenes con anti-SSRF y límites.
- **Ranking:** similitud facial, confianza combinada, nivel de coincidencia, deduplicación por URL y orden final.
- **18 pruebas superadas** con pytest (ranking, alias, parser web, imagen inversa, matching y SSE completo).
- **Workflow de GitHub Actions** para frontend y pruebas de backend.
- Documentación en `README.md`, `backend/README.md` y `REPORTE_PROYECTO.md`.

## Archivos modificados

- `index.html`, `css/styles.css`, `js/app.js` — frontend existente.
- `backend/app/main.py` — creado.
- `backend/app/routes.py` — creado.
- `backend/app/config.py` — creado.
- `backend/app/models.py` — creado.
- `backend/app/search.py` — creado.
- `backend/app/face.py` — creado.
- `backend/app/matching.py` — creado.
- `backend/app/ranking.py` — creado.
- `backend/app/images.py` — creado.
- `backend/app/websearch.py` — creado.
- `backend/app/aliases.py` — creado.
- `backend/app/modules/base.py` — creado.
- `backend/app/modules/reverse_image.py` — creado.
- `backend/app/modules/social.py` — creado.
- `backend/app/modules/email_lookup.py` — creado.
- `backend/app/modules/phone_lookup.py` — creado.
- `backend/app/modules/web_lookup.py` — creado.
- `backend/tests/` — 6 archivos de prueba.
- `backend/requirements.txt`, `requirements-dev.txt`, `requirements-ml.txt`, `pytest.ini`, `.env.example` — creados.
- `backend/README.md` — creado.
- `README.md` — creado.
- `REPORTE_PROYECTO.md` — actualizado con el backend.
- `.github/workflows/build.yml` — añadido job de pruebas de backend.

## Siguiente paso exacto

1. Copiar `backend/.env.example` a `backend/.env` y configurar claves si se van a usar proveedores externos (`RASTRO_SERPAPI_KEY`, `RASTRO_SERPER_API_KEY`, `RASTRO_GITHUB_TOKEN`, etc.).
2. En un entorno Linux x86_64, instalar `backend/requirements-ml.txt` para habilitar el matching facial real con InsightFace; el modelo `buffalo_l` se descarga en la primera ejecución.
3. Opcional: conectar el frontend al backend reemplazando la simulación de `js/app.js` por un cliente SSE contra `POST /api/search/stream`.
