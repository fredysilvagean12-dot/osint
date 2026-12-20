# ESTADO

## Lo completado

- **Claves guardadas en `backend/.env`** (no se versiona): `RASTRO_IMGBB_API_KEY` y `RASTRO_SERPAPI_KEY`.
- **Servidores reiniciados:** backend en `http://127.0.0.1:8000` y frontend en `http://127.0.0.1:8080`. `/api/health` responde con `providers.imgbb=true` y `providers.serpapi_google_lens=true`.
- **SerpApi verificada:** la clave es válida (plan gratuito, 250 búsquedas restantes al momento de la comprobación).
- **ImgBB bloqueada:** `api.imgbb.com` devuelve `code 103 · You have been forbidden to use this website` con cualquier formato (base64, multipart, clave en query o cuerpo) y cualquier User-Agent desde esta red. La subida no se completa, así que Google Lens no recibe URL pública por ahora.

- **Búsqueda inversa real de la foto:** el backend sube la imagen a **ImgBB** (`app/uploader.py`) para obtener una URL pública y consulta **Google Lens vía SerpApi** (`app/modules/reverse_image.py`). Los resultados llegan estructurados con enlace, título, miniatura y nivel de coincidencia.
- **CORS habilitado** para `http://127.0.0.1:8080`, `http://127.0.0.1:8000` y `https://fredysilvagean12-dot.github.io` (además de los orígenes de desarrollo previos).
- **API Keys desde `.env`:** `backend/.env.example` documenta `RASTRO_IMGBB_API_KEY` y `RASTRO_SERPAPI_KEY`; `backend/.env` local ya tiene los campos para pegar las claves.
- **Frontend conectado al backend real:** comprueba `/api/health` al cargar y cada 20 s; la píldora superior muestra **Conectado** o **Modo demostración** (solo si el servidor no responde). El formulario consume el stream SSE (`session`, `module`, `face`, `result`, `complete`) y pinta progreso y resultados reales con enlace, título, miniatura, pistas y nivel de coincidencia.
- **Campo `city`** añadido al endpoint y usado en los dorks web.
- **Sin dependencias pesadas nuevas:** solo se usa `httpx` (ya presente); nada de TensorFlow ni dlib. La comparación facial por embeddings sigue siendo opcional (`requirements-ml.txt`) y no es necesaria para la búsqueda inversa.
- **20 pruebas superadas** con pytest (18 anteriores + 2 de la subida a ImgBB).
- Servidor FastAPI reiniciado en `http://127.0.0.1:8000` y frontend en `http://127.0.0.1:8080`.

## Archivos modificados

- `backend/app/config.py` — orígenes CORS y claves ImgBB/SerpApi.
- `backend/app/models.py` — campo `city` en `SearchQuery`.
- `backend/app/routes.py` — formulario `city` y proveedores en `/api/health`.
- `backend/app/modules/reverse_image.py` — resolución de URL pública vía ImgBB antes de Google Lens.
- `backend/app/modules/web_lookup.py` — dork con ciudad.
- `backend/app/uploader.py` — nuevo: subida de imagen a ImgBB.
- `backend/tests/test_uploader.py` — nuevas pruebas de la subida.
- `backend/.env.example` y `backend/.env` — variables nuevas (el `.env` no se versiona).
- `backend/README.md`, `README.md`, `REPORTE_PROYECTO.md` y `ESTADO.md` — documentación actualizada.
- `index.html`, `js/app.js` y `css/styles.css` — conexión real, indicador Conectado/Demostración, render de resultados reales y estilos.

## Siguiente paso exacto

1. Resolver el bloqueo de ImgBB: entrar en https://api.imgbb.com/ y regenerar/comprobar la clave; si el bloqueo es por red/IP, probar otra conexión o decidir un host alternativo (por ejemplo catbox.moe o 0x0.st) para implementarlo como fallback en `backend/app/uploader.py`.
2. Mientras tanto, Google Lens ya funciona si se envía `public_image_url` con una URL pública de la foto (campo disponible en la API, aún no en el formulario del frontend).
3. Tras resolverlo, abrir `http://127.0.0.1:8080`, subir una foto y lanzar la búsqueda: la píldora debe decir **Conectado** y aparecerán coincidencias reales.
