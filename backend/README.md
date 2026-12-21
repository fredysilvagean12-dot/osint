# Rastro OSINT API

Backend en **FastAPI + asyncio** que recibe una foto y pistas opcionales (nombre, correo, teléfono, ciudad), ejecuta cinco módulos de rastreo en paralelo y transmite los resultados por **Server-Sent Events (SSE)**, ordenados por similitud facial y nivel de coincidencia.

> Uso responsable: solo fuentes públicas, sin eludir autenticaciones ni muros de pago. Los resultados son indicios, no prueba de identidad.

---

## 1. Requisitos

- Python 3.11+
- Dependencias base: FastAPI, Uvicorn, httpx, python-multipart, dnspython, phonenumbers, python-dotenv.
- Para comparación facial real en Termux/Android: `pkg install python-numpy python-onnxruntime opencv-python python-scipy python-scikit-image build-essential`, luego `pip install --no-deps insightface` (+ `tqdm`, `requests`, `cython`). En Linux x86_64 existe `requirements-ml.txt` con wheels.

## 2. Instalación y ejecución

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
# Comparación facial real (Linux/macOS con wheels disponibles):
pip install -r requirements-ml.txt

cp .env.example .env        # opcional
uvicorn app.main:app --reload --port 8000
```

Documentación interactiva: `http://127.0.0.1:8000/docs`

> En Termux/Android aarch64 puede no haber wheels de `opencv-python-headless`, `onnxruntime` o `insightface`. El backend está diseñado para funcionar sin ellas: detecta lo disponible y degrada el motor facial sin tumbar el resto de la búsqueda. Para el pipeline facial completo se recomienda un entorno Linux x86_64 o un contenedor.

La primera ejecución con InsightFace descarga el modelo (`buffalo_l` por defecto) en `~/.insightface`. Puede tardar varios minutos.

## 3. Endpoint

### `POST /api/search/stream`

`multipart/form-data`:

| Campo | Tipo | Obligatorio | Descripción |
| --- | --- | --- | --- |
| `image` | archivo | Sí | JPG, PNG, WEBP, GIF o BMP. Máximo 10 MB por defecto. |
| `name` | texto | No | Nombre o alias (máx. 120). |
| `email` | texto | No | Correo (máx. 254). |
| `phone` | texto | No | Teléfono, idealmente E.164 (máx. 32). |
| `city` | texto | No | Ciudad o país (máx. 80); se usa en los dorks web. |
| `public_image_url` | texto | No | URL pública de la imagen para Google Lens. Si falta, el backend sube la foto temporalmente a catbox.moe (o 0x0.st) y obtiene una URL pública. |

Respuesta: `text/event-stream` (no se almacena la imagen ni los resultados).

Ejemplo:

```bash
curl -N -X POST http://127.0.0.1:8000/api/search/stream \
  -F "image=@retrato.jpg" \
  -F "name=Ana Pérez" \
  -F "email=ana.perez@example.com" \
  -F "phone=+51999999999"
```

### Eventos SSE

```
event: session
data: {"id":"...","modules":[...],"input":{"has_image":true,"has_name":true,...}}

event: module
data: {"id":"reverse_image","label":"Búsqueda inversa de imagen","status":"running"}

event: module
data: {"id":"email","label":"Verificación de correo y alias","status":"done","count":1,"meta":{"syntax":true,"mx_found":true,...}}

event: face
data: {"engine":"insightface","detected":true,"comparable":true,"faces_detected":1,"det_score":0.92}

event: phase
data: {"id":"matching","label":"Comparando rostros y ordenando","status":"running"}

event: result
data: {"id":"...","platform":"LinkedIn","title":"...","similarity":96.0,"confidence":93.2,"match_level":"muy_alta","matched_clues":["nombre","rostro","web"],...}

event: complete
data: {"total":8,"elapsed_ms":3410,"sorted_by":["similarity","match_level"]}
```

- El estado de cada módulo se emite en vivo mientras los cinco corren en paralelo.
- Los `result` se emiten al final, ya fusionados y ordenados globalmente. Ordenar en tiempo real mientras hay módulos pendientes no puede garantizar el orden global; por eso el stream prioriza progreso en vivo + resultados finales correctamente ordenados.
- Los módulos que fallan emiten `status: "error"` y no bloquean a los demás.

## 4. Arquitectura

```
backend/
├── app/
│   ├── main.py              Creación de la app, lifespan y CORS
│   ├── routes.py            /api/health y /api/search/stream
│   ├── config.py            Settings desde variables RASTRO_*
│   ├── models.py            SearchQuery, Candidate, MatchResult
│   ├── search.py            Orquestador asyncio + emisión SSE
│   ├── face.py              InsightFace/OpenCV y similitud facial
│   ├── matching.py          Compara la cara con fotos de candidatos
│   ├── ranking.py           Puntuación, deduplicación y orden
│   ├── images.py            Límites, sniffing y descarga anti-SSRF
│   ├── uploader.py          Subida temporal de la foto (catbox.moe / 0x0.st)
│   ├── onnx_compat.py       API de metadatos de onnx sobre onnxruntime (Termux)
│   ├── websearch.py         Serper.dev o DuckDuckGo HTML
│   ├── aliases.py           Variantes de alias desde nombre/correo
│   └── modules/
│       ├── base.py          SearchContext y contrato de módulos
│       ├── reverse_image.py Google Lens (SerpApi) / Yandex
│       ├── social.py        GitHub API + dorks en redes
│       ├── email_lookup.py  Sintaxis, MX, desechables, Gravatar
│       ├── phone_lookup.py  phonenumbers + dorks
│       └── web_lookup.py    Dorks abiertos + registros públicos
├── tests/                   Pruebas unitarias y de API
├── requirements.txt
├── requirements-dev.txt
├── requirements-ml.txt
└── .env.example
```

Los módulos implementan `BaseModule.run(SearchContext) -> ModuleOutcome` y reciben los servicios compartidos (cliente HTTP, motor facial, buscador web). Añadir un módulo nuevo es implementar esa interfaz y registrarlo en `build_modules()`.

## 5. Módulos

| Módulo | Qué hace | Proveedores |
| --- | --- | --- |
| `reverse_image` | Búsqueda inversa de la foto y recolección de imágenes candidatas | catbox.moe/0x0.st (URL temporal) + Google Lens vía SerpApi; Yandex Images (API configurable o carga directa opcional) |
| `social` | Busca nombre/alias en redes públicas | GitHub API; dorks en LinkedIn, Instagram y X |
| `email` | Valida sintaxis, extrae alias, comprueba MX/desechable y perfiles públicos | DNS; Gravatar; GitHub (con token) |
| `phone` | Valida, normaliza y busca el número en fuentes públicas | phonenumbers; DuckDuckGo/Serper |
| `web` | Dorks abiertos y consulta a registros públicos | DuckDuckGo HTML / Serper / SearXNG; endpoint JSON de registros |

### Proveedores y variables

| Variable | Uso |
| --- | --- |
| `RASTRO_SERPAPI_KEY` | Google Lens vía SerpApi (motor `google_lens`). |
| `RASTRO_CATBOX_UPLOAD_ENDPOINT` / `RASTRO_ZEROXZERO_UPLOAD_ENDPOINT` | Hosts de la foto (por defecto catbox.moe y 0x0.st; no requieren clave). |
| `RASTRO_SERPER_API_KEY` | Búsqueda web en Google vía Serper.dev; si falta, se usa DuckDuckGo HTML. |
| `RASTRO_SEARXNG_URLS` / `RASTRO_ENABLE_SEARXNG` | Capa SearXNG en paralelo: lista de instancias separada por comas (requieren `format=json` habilitado) y flag para activarla. Si una instancia falla, responde 429/403 o no da JSON, se rota a la siguiente. |
| `RASTRO_GITHUB_TOKEN` | Eleva límites de la API de GitHub y habilita búsqueda por correo. |
| `RASTRO_YANDEX_IMAGES_API_URL` / `RASTRO_YANDEX_API_KEY` | API de imágenes de Yandex (endpoint propio o de terceros). |
| `RASTRO_ENABLE_YANDEX_UPLOAD` | Carga directa al endpoint público de Yandex. **Envía la imagen a Yandex**; desactivado por defecto. |
| `RASTRO_PUBLIC_RECORDS_ENDPOINT` / `RASTRO_PUBLIC_RECORDS_API_KEY` | Endpoint JSON de registros públicos (por ejemplo, un proxy propio de SUNAT). |

El endpoint de registros acepta una lista JSON o un objeto con `results`/`data`. Cada elemento puede traer `razon_social`/`name`/`title`, `url`/`source_url`, `estado`/`summary`/`description`.

## 6. Comparación facial

1. `FaceEngine` decodifica la imagen con OpenCV y detecta el rostro de mayor área.
2. Con InsightFace (`buffalo_l`) obtiene un embedding 512-D normalizado.
3. Por cada candidato con `image_url`, descarga la imagen (límite de tamaño + bloqueo de hosts privados) y calcula similitud coseno.
4. El coseno se calibra a 0–100 con `(cos - 0.1) / 0.7`, acotado a `[0, 100]`.
5. Si el porcentaje supera `RASTRO_FACE_MATCH_THRESHOLD` (45 por defecto), se añade la pista `rostro`.

Sin InsightFace, OpenCV aún puede detectar caras, pero no hay embedding y la similitud queda en 0; el ranking usa las pistas textuales. Sin OpenCV, el motor facial se marca como `unavailable`.

En Termux/Android el motor está verificado con `buffalo_s`: el paquete `onnx` no existe en Termux, así que `app/onnx_compat.py` proporciona su API de metadatos sobre `onnxruntime`, y `FaceAnalysis` se crea con `static_shape_sessions=False` para evitar reescribir el grafo.

## 7. Ranking

Cada resultado trae:

- `similarity`: porcentaje de similitud facial (0 si no se pudo comparar).
- `confidence`: `0.8 * similarity + 0.2 * confianza_de_pistas` cuando hay rostro; solo pistas si no lo hay.
- `match_level`: `muy_alta` (≥85), `alta` (≥70), `media` (≥50), `baja`.
- `matched_clues`: claves como `nombre`, `correo`, `telefono`, `alias`, `web`, `registro`, `imagen`, `rostro`.

Orden final: `similarity` desc, luego `match_level`, cantidad de pistas y `confidence`. Se deduplica por URL canónica y se fusionan las pistas de duplicados.

## 8. Seguridad, privacidad y límites

- No se guardan imágenes ni resultados: todo vive en memoria durante la petición.
- Descargas remotas con límite de tamaño, solo HTTP(S), redirecciones controladas y bloqueo de IPs privadas/reservadas (anti-SSRF).
- No se hace sondeo SMTP ni se intenta acceder a cuentas privadas.
- No se evade autenticación, CAPTCHA ni términos de servicio de los proveedores.
- El uso de APIs de terceros y sus límites es responsabilidad de quien despliega el servicio.
- La detección facial puede fallar con poca luz, ángulos extremos, imágenes grupales o ilustraciones.
- Un porcentaje alto es una pista, no una identificación.

## 9. Pruebas

```bash
pip install -r requirements-dev.txt
pytest
```

Las pruebas cubren ranking y deduplicación, alias, parser de DuckDuckGo, proveedores de imagen inversa, matching facial con dobles y el flujo SSE completo con la app FastAPI en modo offline.
