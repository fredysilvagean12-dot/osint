# ESTADO

## Lo completado

- **Backend desplegado en Modal:** `modal_app.py` sirve la app FastAPI de `backend/` con `@modal.asgi_app()` en
  `https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run` (imagen Python 3.11 con
  `buffalo_l` pre-descargado y secretos `osint-secrets`).
- **Subida de imagen robusta:** `uploader.py` prueba `catbox` → `pomf.lain.la` → `qu.ax` → `tmpfiles` → `0x0`
  y solo acepta una URL que responda `200/206` con `Content-Type: image/*`. El recorte facial usa un margen del
  42 % (pelo y hombros) antes de enviar la imagen a Google Lens.
- **Búsqueda progresiva en paralelo:** el orquestador (`search.py`) lanza los módulos activos como tareas
  concurrentes y cada módulo usa `asyncio.gather` para sus consultas:
  - Foto → búsqueda inversa con recorte facial (Lens/Yandex) y comparación de vectores con `buffalo_l`.
  - Nombre/alias → dorks dirigidos a Instagram, TikTok, Facebook, X y LinkedIn (más GitHub), con descarga de
    miniaturas/avatares (`og:image`) para compararlos biométricamente contra la foto subida.
  - Correo/teléfono → verificación y búsqueda en paralelo, cruzando las coincidencias con los perfiles
    encontrados por foto y nombre (`correlation.py` propaga pistas por perfil, handle y alias del correo).
- **Ranking de certeza progresiva (`ranking.py`):**
  - 1 pista → `Confianza base`; 2 pistas → `Alta certeza` (+14 puntos); 3 o más → `Máxima certeza ·
    Identidad confirmada` (+24 puntos).
  - Penalización de homónimos: si coincide por nombre pero la similitud facial es baja, el puntaje se
    multiplica por 0.55 para descartar personas distintas con el mismo nombre.
  - Deduplicación por URL canónica y orden por confianza, certeza, nivel y similitud.
- **Interfaz:** cada tarjeta muestra las insignias de pistas, el nivel de certeza (`N pistas`) y la línea de
  evidencia (por ejemplo `Rostro 85 % + Alias` o `3 pistas unidas`). La síntesis resume cuántos resultados
  alcanzan alta o máxima certeza. El evento SSE `plan` indica el techo de certeza según los datos ingresados.
- **Pruebas:** `backend/.venv/bin/python -m pytest -q` → **40 pruebas aprobadas**.
- **Despliegue:** los dos flujos de GitHub Actions (`Build y despliegue web` y `Deploy to Modal`) terminaron en
  verde para el commit de certeza progresiva.
- **Yandex Images activado:** en local ya estaba con `RASTRO_ENABLE_YANDEX_UPLOAD=true` en `backend/.env`
  (verificado: `enable_yandex_upload=True`, sin API propia). En el despliegue de Modal se agregó la misma
  variable al secreto `osint-secrets` dentro de `deploy-modal.yml`, porque el workflow lo recrea con
  `--force` en cada push. Nota: la carga directa envía la imagen a Yandex.
- **Capa SearXNG en paralelo:** `websearch.py` consulta las instancias de `RASTRO_SEARXNG_URLS` con
  `format=json` y rota a la siguiente si una falla, responde 429/403 o no entrega JSON, con presupuesto
  acotado (15 s total). Corre concurrentemente con el proveedor principal dentro de `search()` y todo pasa
  por `dedupe_hits()`. Verificado en vivo: `searxng.world` y `suche.rzgierskopp.de` responden JSON
  (3 hits de DuckDuckGo + 2 de SearXNG sin duplicados); el resto de públicas suele bloquearlo.
- **SearXNG privado en Modal:** `modal_searxng.py` instala SearXNG desde su código oficial en
  `debian_slim` (la imagen Docker oficial no es ejecutable en Modal) y lo arranca en `127.0.0.1:8081`;
  `searxng_proxy.py` expone `[::]:8080` con `Authorization: Bearer` y la raíz `/` responde 200 sin token
  para el healthcheck. Endpoint: `https://fredysilvagean12--osint-searxng-private-searxng.us-east.modal.run`.
  El token está en el secreto de GitHub `RASTRO_SEARXNG_BEARER_TOKEN`, en `searxng-secrets` y en
  `osint-secrets`. Con escala a cero el arranque en frío ronda 1-2 minutos.

## Archivos modificados

- `backend/app/search.py` — plan progresivo, correlación y resumen de certeza por SSE.
- `backend/app/ranking.py` — niveles de certeza, bonos y penalización de homónimos.
- `backend/app/correlation.py` — cruce de pistas por perfil, handle y alias.
- `backend/app/matching.py` — comparación facial de avatares y marca `rostro`.
- `backend/app/modules/social.py` — dorks en 5 redes y relleno de avatares.
- `backend/app/modules/reverse_image.py` — recorte facial antes de la búsqueda inversa.
- `backend/app/modules/email_lookup.py`, `backend/app/modules/phone_lookup.py` — consultas en paralelo.
- `backend/app/routes.py` — `/api/health` con niveles de certeza y umbral facial.
- `js/app.js`, `index.html`, `css/styles.css` — evidencia y certeza en las tarjetas.
- `backend/tests/` — pruebas de correlación, imágenes, teléfono, ranking y websearch.
- `backend/app/config.py` — `searxng_urls` y `enable_searxng`.
- `backend/app/websearch.py` — `_search_searxng`, `_search_primary` y `dedupe_hits`.
- `backend/tests/test_websearch.py` — pruebas de rotación SearXNG, flag y deduplicación.
- `backend/.env`, `backend/.env.example` — variables SearXNG (flag activado en local).
- `modal_searxng.py` — app SearXNG privada en Modal (instalación desde código oficial, proxy y escala a cero).
- `searxng/settings.yml` — configuración JSON, sin limiter y con logs en WARNING.
- `backend/app/searxng_proxy.py`, `backend/tests/test_searxng_proxy.py` — proxy Bearer con healthcheck en `/` y pruebas.
- `.github/workflows/deploy-modal.yml` — `RASTRO_ENABLE_YANDEX_UPLOAD=true` y `RASTRO_ENABLE_SEARXNG=true` en el secreto de Modal.
- `backend/README.md` — variables y módulos con SearXNG.
- `README.md`, `ESTADO.md` — documentación.

## Siguiente paso exacto

0. **Bloqueo actual:** el workspace de Modal respondió `has exceeded its spend limit`. Hay que recargar
   saldo o subir el límite en los ajustes de Modal; sin eso no arrancan contenedores nuevos ni se puede
   verificar en vivo el SearXNG privado. El último workflow de despliegue falla solo por ese motivo.
1. Cuando el límite esté resuelto, verificar el SearXNG privado: `GET /` debe dar 200 y
   `GET /search?q=test&format=json` con `Authorization: Bearer` debe dar 200 JSON. Si no aparecen
   resultados con `engine` `searxng`, revisar los logs de la app `osint-searxng` en Modal.
2. Probar una búsqueda con foto en la web para confirmar que Yandex Images responde además de Google Lens.
3. Probar la web (`https://fredysilvagean12-dot.github.io/osint/`) con una búsqueda que agregue pistas de una
   en una (foto → nombre → correo/teléfono) y comprobar que el nivel de certeza sube.
4. Si un resultado esperado no aparece, revisar el evento SSE `cross` (pistas cruzadas) y la línea de evidencia
   de la tarjeta para ver qué pista no coincidió.
