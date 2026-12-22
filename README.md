# Rastro · Panel OSINT

Aplicación web en español para consolidar pistas de fuentes abiertas, compuesta por un **frontend estático** y un **backend FastAPI** que ejecuta cinco módulos de rastreo en paralelo y transmite resultados por **Server-Sent Events (SSE)**.

| Recurso | Enlace |
| --- | --- |
| Repositorio | [github.com/fredysilvagean12-dot/osint](https://github.com/fredysilvagean12-dot/osint) |
| Demo del frontend | [fredysilvagean12-dot.github.io/osint](https://fredysilvagean12-dot.github.io/osint/) |
| API en Modal (por defecto) | [fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run/docs](https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run/docs) |
| API local (al encender el backend) | `http://127.0.0.1:8000/docs` |

> **Uso responsable:** el proyecto trabaja solo con fuentes públicas. No accede a cuentas privadas, no elude autenticaciones ni CAPTCHA y no realiza sondeos SMTP. Un porcentaje de similitud facial es una pista, nunca una prueba de identidad.

---

## 1. Resumen del proyecto

Rastro se divide en dos piezas independientes que comparten lenguaje visual y modelo de datos:

- **Frontend:** panel responsive con carga de foto, nombre/alias, pistas opcionales (correo, teléfono, ciudad/país), progreso de cinco motores, síntesis de hallazgos y tarjetas ordenadas por relevancia. Por defecto se conecta al backend desplegado en Modal (`https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run`); con `?rastro-api=http://127.0.0.1:8000` puede usar el backend local, y solo cae a datos simulados si ninguno responde.
- **Backend:** API que recibe `multipart/form-data` (imagen + pistas), ejecuta los módulos con `asyncio`, compara rostros con InsightFace/OpenCV cuando están disponibles y emite por SSE los resultados finales ordenados por similitud facial y nivel de coincidencia.

| Ficha técnica | Detalle |
| --- | --- |
| Tipo | Aplicación web de utilidad (no es un videojuego) |
| Orientación | Vertical natural; no oculta barras del sistema |
| Frontend | HTML5, CSS3, JavaScript vanilla |
| Backend | Python 3.11+, FastAPI, asyncio, httpx |
| Streaming | SSE (`text/event-stream`) |
| Visión | InsightFace, OpenCV y NumPy (opcionales) |
| Pruebas | 51 pruebas de backend + verificaciones de frontend con jsdom |
| CI/CD | GitHub Actions → GitHub Pages + ZIP descargable |
| Estado | Frontend conectado al backend local; InsightFace activo en Termux; modo demostración solo si el servidor está apagado |

---

## 2. Cómo se construyó el proyecto

### 2.1 Frontend

1. Se maquetó `index.html` con una cabecera de marca, el formulario de búsqueda, el panel de progreso, el bloque de síntesis y la lista de resultados. Los iconos son un sprite SVG inline propio, sin fuentes ni librerías externas.
2. Se creó un sistema de diseño en `css/styles.css`: tokens de color (`#F8FAFC` de fondo, tarjetas blancas, acento `#2563EB`, verde para coincidencias), radios, sombras amplias y suaves, tipografía del sistema y estados de foco accesibles.
3. El layout principal usa CSS Grid con `minmax(0, 2fr) minmax(0, 3fr)`, equivalente al **40 % / 60 %** solicitado. Por debajo de 900 px las columnas se apilan; a 640 px se ajustan tipografía, espaciados, avatares y campos.
4. `js/app.js` implementa la carga de imagen por clic o arrastre, la vista previa con `URL.createObjectURL`, el acordeón de pistas, la validación, la animación del progreso de los cinco motores, la generación de la síntesis y el reinicio de la búsqueda.
5. Se cuidaron los estados inicial, cargando (esqueletos con shimmer), completado y error, además de `prefers-reduced-motion` y las áreas seguras (`env(safe-area-inset-*)`).
6. Se añadió la conexión real: al cargar la página se consulta `GET /api/health`; la píldora superior muestra **Conectado** si el backend responde y **Modo demostración** solo si está apagado. Al enviar el formulario se hace `POST /api/search/stream` con `FormData` y se leen los eventos SSE (`session`, `module`, `face`, `result`, `complete`) para actualizar el progreso y pintar los resultados reales.
7. Se verificó la interacción con jsdom: apertura del acordeón, validaciones, rastreo al 100 %, ocho tarjetas ordenadas, búsqueda solo con foto y reinicio.

### 2.2 Backend

1. Se creó una app FastAPI modular con `create_app()`, `lifespan` para el cliente HTTP compartido, CORS configurable y documentación automática en `/docs`.
2. Se definieron contratos internos (`SearchContext`, `BaseModule`, `ModuleOutcome`, `Candidate`) y el modelo de salida `MatchResult`.
3. Se implementaron cinco módulos async independientes: búsqueda inversa de imagen, nombre/alias en redes, correo y alias, teléfono y web abierta/registros públicos.
4. `SearchOrchestrator` lanza los módulos como tareas concurrentes, aplica timeout por módulo, aísla errores, emite estados en vivo por una cola `asyncio.Queue` y envía heartbeats si una fuente tarda.
5. `FaceEngine` decodifica la imagen con OpenCV, detecta el rostro de mayor área y obtiene un embedding 512-D normalizado con InsightFace (`buffalo_l`). Si faltan dependencias, degrada a detección OpenCV o a modo sin rostro.
6. `FaceMatcher` descarga las fotos de perfil candidatas con validación anti-SSRF y límite de tamaño, calcula similitud coseno y convierte el valor a porcentaje 0–100.
7. `ranking.py` combina similitud facial y pistas, asigna nivel de coincidencia, deduplica por URL canónica y ordena el resultado final.
8. Se añadieron 51 pruebas con pytest y un job de backend en GitHub Actions.

### 2.3 Decisiones de diseño

- Estética SaaS minimalista y luminosa: el azul se reserva para acciones y datos vivos; el verde identifica pistas que coincidieron.
- El progreso de los módulos se transmite en vivo, pero los resultados se emiten al final ya ordenados globalmente: mientras haya módulos pendientes no es posible garantizar un orden definitivo.
- Los proveedores externos son opcionales. Sin claves, el backend usa fuentes abiertas (DuckDuckGo HTML, GitHub público, DNS, Gravatar) y sigue siendo funcional.
- La comparación facial nunca inventa un porcentaje: si no hay embedding o foto comparable, la similitud queda en 0 y el ranking usa las pistas textuales.
- No se persisten imágenes ni resultados; todo vive en memoria durante la petición.

---

## 3. Arquitectura de archivos

```
osint/
├── index.html                     Pantalla principal y sprite de iconos SVG
├── css/
│   └── styles.css                 Sistema de diseño, componentes y responsive
├── js/
│   └── app.js                     Interacción, progreso simulado y render del frontend
├── backend/
│   ├── app/
│   │   ├── main.py                Creación de FastAPI, lifespan y CORS
│   │   ├── routes.py              /api/health y /api/search/stream
│   │   ├── config.py              Settings desde variables RASTRO_*
│   │   ├── models.py              SearchQuery, Candidate, ModuleOutcome, MatchResult
│   │   ├── search.py              Orquestador asyncio + emisión SSE
│   │   ├── face.py                InsightFace/OpenCV, embeddings y comparación
│   │   ├── matching.py            Enriquecimiento de candidatos con similitud
│   │   ├── ranking.py             Certeza progresiva, confianza, deduplicación y orden
│   │   ├── correlation.py         Cruce de pistas por perfil, handle y dominio
│   │   ├── images.py              Sniffing, límites y descarga anti-SSRF
│   │   ├── websearch.py           Serper.dev, DuckDuckGo HTML, SearXNG y SerpApi dirigido
│   │   ├── aliases.py             Variantes de alias desde nombre y correo
│   │   └── modules/
│   │       ├── base.py            Contexto compartido y contrato de módulos
│   │       ├── reverse_image.py   Google Lens (SerpApi) y Yandex Images
│   │       ├── social.py          GitHub API + dorks en 5 redes con miniaturas
│   │       ├── email_lookup.py    Sintaxis, MX, desechables y Gravatar
│   │       ├── phone_lookup.py    phonenumbers + búsqueda pública
│   │       └── web_lookup.py      Dorks abiertos + registros públicos
│   ├── tests/                     51 pruebas: ranking, certeza, correlación, alias, API, SSE...
│   ├── requirements.txt           Dependencias base
│   ├── requirements-dev.txt       Base + pytest
│   ├── requirements-ml.txt        Base + OpenCV/InsightFace/ONNX Runtime
│   ├── pytest.ini
│   ├── .env.example               Plantilla de configuración
│   └── README.md                  Documentación detallada de la API
├── .github/
│   └── workflows/
│       ├── build.yml              Web + pruebas de backend + despliegue Pages
│       └── deploy-modal.yml       Secretos y despliegue del backend y SearXNG en Modal
├── searxng/
│   ├── settings.yml               Configuración JSON, sin limiter, logs en WARNING
│   └── modal_entrypoint.sh        Entrypoint compatible con Modal
├── modal_app.py                  Backend FastAPI desplegado en Modal
├── modal_searxng.py              SearXNG privado + proxy Bearer en Modal
├── Dockerfile                    Imagen alternativa para un Space (puerto 7860)
├── .gitignore
├── REPORTE_PROYECTO.md            Reporte de construcción y decisiones
├── ESTADO.md                      Estado actual y siguiente paso
└── README.md                      Este documento
```

`.venv/` y `.env` existen solo en local y están excluidos de Git.

---

## 4. Tecnologías, lenguajes y librerías

| Área | Herramientas |
| --- | --- |
| Frontend | HTML5, CSS3 (Grid, Flexbox, custom properties, gradientes cónicos), JavaScript ES2020+, SVG inline |
| Backend | Python 3.11+, FastAPI, Uvicorn, asyncio, Pydantic |
| Red HTTP | httpx, python-multipart |
| Datos públicos | dnspython (MX), phonenumbers (teléfono), Gravatar, GitHub API, DuckDuckGo HTML, Serper.dev (opcional), SearXNG (opcional) |
| Visión | NumPy, OpenCV, InsightFace `buffalo_l`, ONNX Runtime (todos opcionales) |
| Configuración | python-dotenv, variables de entorno `RASTRO_*` |
| Pruebas | pytest, FastAPI TestClient, jsdom (verificación del frontend) |
| DevOps | Git, GitHub CLI, GitHub Actions, GitHub Pages, Node.js 20 en CI |

**Versiones observadas en local (Termux, Python 3.14):** FastAPI 0.168.3, httpx 0.29.0, Uvicorn 0.58.0, Pydantic 2.14.4, dnspython 2.9.2, phonenumbers 9.0.45. En CI se usa Python 3.11 con las versiones resueltas por `requirements-dev.txt`.

---

## 5. Frontend en detalle

- **Columna izquierda (40 %):** zona de carga con arrastre y vista previa, campo de nombre/alias, acordeón "Más pistas" (correo, teléfono, ciudad/país), botón **Iniciar Búsqueda** y panel de progreso de cinco motores.
- **Columna derecha (60 %):** bloque **Síntesis de Hallazgos** (mejor coincidencia, fuentes, pistas usadas y nivel de certeza) y lista de tarjetas con avatar, plataforma, enlace directo, anillo de similitud, insignias verdes y la línea de evidencia (`Rostro 84 % + Alias`, `3 pistas unidas`).
- **Responsive:** dos columnas en escritorio; una sola columna en móvil, con el formulario primero y los resultados después.
- **Accesibilidad:** etiquetas asociadas, `aria-expanded`, `role="progressbar"`, región de estado `aria-live`, `inert` en el acordeón cerrado, foco visible y respeto por movimiento reducido.
- **Sin dependencias de ejecución:** se abre directamente con un servidor estático.

Para verlo:

```bash
cd /data/data/com.termux/files/home/osint
python3 -m http.server 8080
```

Abrir `http://localhost:8080`.

---

## 6. Backend en detalle

### 6.1 Endpoint

`POST /api/search/stream` (`multipart/form-data`):

| Campo | Obligatorio | Descripción |
| --- | --- | --- |
| `image` | Sí | JPG, PNG, WEBP, GIF o BMP. Máximo 10 MB por defecto. |
| `name` | No | Nombre o alias (máx. 120). |
| `email` | No | Correo (máx. 254). |
| `phone` | No | Teléfono, idealmente E.164 (máx. 32). |
| `public_image_url` | No | URL pública de la imagen para Google Lens vía SerpApi. |

También existe `GET /api/health` para comprobar el estado, el motor facial disponible y los módulos cargados.

### 6.2 Eventos SSE

```
event: session
data: {"id":"...","modules":[...],"input":{"has_image":true,"has_name":true,...}}

event: plan
data: {"clues":[{"id":"foto","active":true,"engine":"buffalo_l"},...],"active_clues":["foto","nombre"],"max_certainty":"alta","max_certainty_label":"Alta certeza"}

event: module
data: {"id":"reverse_image","label":"Búsqueda inversa de imagen","status":"running"}

event: module
data: {"id":"email","status":"done","count":1,"meta":{"syntax":true,"mx_found":true,...}}

event: cross
data: {"candidates":9,"with_two_or_more_clues":4,"clues":["correo","imagen","nombre","rostro"]}

event: face
data: {"engine":"insightface","detected":true,"comparable":true,"faces_detected":1,"det_score":0.92}

event: phase
data: {"id":"matching","label":"Comparando rostros y ordenando","status":"running"}

event: result
data: {"platform":"LinkedIn","similarity":96.0,"confidence":100.0,"match_level":"muy_alta","certainty_level":"alta","certainty_label":"Alta certeza","evidence_count":2,"evidence":["nombre","rostro"],"matched_clues":["nombre","rostro","web"],...}

event: complete
data: {"total":8,"elapsed_ms":3410,"sorted_by":["certainty","confidence","similarity"],"certainty":{"base":5,"alta":2,"maxima":1}}
```

El evento `plan` muestra hasta qué nivel de certeza puede llegar la búsqueda con las pistas ingresadas; `cross` resume el cruce previo a la comparación facial.

### 6.3 Módulos async

| Módulo | Función | Fuentes |
| --- | --- | --- |
| `reverse_image` | Búsqueda inversa y recolección de imágenes candidatas | Google Lens vía SerpApi; Yandex Images |
| `social` | Nombre/alias en redes públicas | GitHub API; dorks dirigidos en Instagram, TikTok, Facebook, X y LinkedIn (SerpApi con miniaturas si hay clave) |
| `email` | Validación, alias, MX, desechables y perfiles | DNS, Gravatar, GitHub |
| `phone` | Validación y búsqueda pública | phonenumbers; DuckDuckGo/Serper |
| `web` | Dorks abiertos y registros públicos | DuckDuckGo HTML/Serper/SearXNG; endpoint JSON de registros |

Se ejecutan simultáneamente con asyncio y un timeout configurable por módulo (`RASTRO_MODULE_TIMEOUT`, 35 s por defecto). Solo se lanzan los módulos cuya pista existe; después, `correlation.py` cruza las pistas entre candidatos del mismo perfil (host + handle) y del mismo alias entre plataformas.

### 6.4 Pipeline facial

1. OpenCV decodifica la imagen y, si InsightFace está disponible, se detecta la cara de mayor área.
2. Se obtiene un embedding 512-D normalizado con el modelo configurado (`RASTRO_INSIGHTFACE_MODEL`, por defecto `buffalo_l`; en Termux se usa `buffalo_s` con detección a 320 px por memoria y velocidad).
3. Por cada candidato con `image_url`, se descarga la imagen con límites de tamaño y bloqueo de hosts privados.
4. Se calcula similitud coseno y se calibra a porcentaje: `(cos - 0.1) / 0.7`, acotado a 0–100.
5. Si el porcentaje supera `RASTRO_FACE_MATCH_THRESHOLD` (45 %), se añade la pista `rostro`.

En Termux/Android el motor corre con `pkg install python-numpy python-onnxruntime opencv-python` + `insightface`. Como no existe paquete `onnx`, `app/onnx_compat.py` aporta su API de metadatos sobre onnxruntime. Verificado en el dispositivo: misma foto = 100 %, personas distintas = 0 %. Sin InsightFace, OpenCV todavía puede detectar caras, pero no hay comparación; sin OpenCV, el motor facial se marca como no disponible y el resto de la búsqueda continúa.

### 6.5 Ranking y certeza progresiva

- `similarity`: similitud facial 0–100 calculada con `buffalo_l`.
- `confidence`: `0.8 * similitud + 0.2 * confianza de pistas` cuando hay rostro; solo pistas cuando no. Sobre esa base se suma la bonificación de certeza.
- `match_level`: `muy_alta` (≥85), `alta` (≥70), `media` (≥50), `baja`.
- **Índice de certeza** (`certainty_level`, `certainty_label`, `evidence_count`, `evidence`):
  - 1 pista (rostro o texto): `base` · Confianza base · bonificación 0.
  - 2 pistas cruzadas (p. ej. rostro `buffalo_l` + nombre/alias en título, URL o handle): `alta` · Alta certeza · +14.
  - 3 o más pistas cruzadas (rostro + nombre + correo/teléfono): `maxima` · Máxima certeza / Identidad confirmada · +24.
- **Filtro de homónimos:** si el perfil coincide por nombre pero la imagen comparada tiene similitud facial por debajo de `RASTRO_FACE_MATCH_THRESHOLD`, la confianza se multiplica por 0.55 y la pista `rostro` no se agrega; así el homónimo baja de prioridad.
- Orden: confianza descendente → nivel de certeza → nivel de coincidencia → similitud.
- Deduplicación por URL canónica, fusionando pistas de duplicados y conservando la mejor evidencia.

### 6.6 Configuración local

El archivo `backend/.env` (excluido de Git) contiene en esta máquina:

```env
RASTRO_CORS_ORIGINS=http://localhost:8080,http://127.0.0.1:8080,http://127.0.0.1:8000,https://fredysilvagean12-dot.github.io
RASTRO_SERPAPI_KEY=
RASTRO_INSIGHTFACE_MODEL=buffalo_s
RASTRO_INSIGHTFACE_DET_SIZE=320
RASTRO_ENABLE_YANDEX_UPLOAD=true
```

La subida temporal de la foto no necesita clave: `app/uploader.py` usa **catbox.moe** y, como respaldos, **pomf.lain.la**, **qu.ax**, **tmpfiles.org** y **0x0.st**; además verifica que la URL devuelta sirva una imagen real (no una página HTML) antes de pasarla a Lens. Solo se necesita **SerpApi** (`RASTRO_SERPAPI_KEY`) para ejecutar `google_lens`; se obtiene en [serpapi.com](https://serpapi.com/manage-api-key) (plan gratuito de 100 búsquedas/mes).

Sin SerpApi, el backend sigue funcionando con las fuentes abiertas (DuckDuckGo, GitHub, DNS, Gravatar), pero no habrá búsqueda inversa por Google Lens. La carga a **Yandex Images** (`RASTRO_ENABLE_YANDEX_UPLOAD=true`) también envía la imagen a un tercero: actívala solo bajo tu responsabilidad. El resto de variables está documentado en `backend/.env.example`.

---

## 7. Instalación y ejecución

### 7.1 Frontend

```bash
cd /data/data/com.termux/files/home/osint
python3 -m http.server 8080
```

Abrir `http://localhost:8080` en el navegador.

### 7.2 Backend

El entorno virtual ya está creado en `backend/.venv` (con acceso a los paquetes nativos de Termux). Para recrearlo desde cero:

```bash
# Dependencias nativas (Termux + TUR; opencv viene del repo x11)
pkg install -y python-numpy python-onnxruntime opencv-python python-scipy \
  python-scikit-image build-essential x11-repo

cd /data/data/com.termux/files/home/osint/backend
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
# InsightFace (sin recompilar onnxruntime):
pip install cython tqdm requests
pip install --no-deps --no-build-isolation insightface
```

Comando exacto para encenderlo (desde Termux):

```bash
cd /data/data/com.termux/files/home/osint/backend && .venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 7.3 Probarlo desde el navegador del celular

1. Enciende el backend con el comando anterior y deja Termux abierto.
2. Abre en el navegador del teléfono: **`http://127.0.0.1:8000/docs`**
3. Despliega `POST /api/search/stream` → **Try it out**.
4. En `image`, toca el selector de archivo y elige una foto de tu galería.
5. Opcionalmente completa `name`, `email` y `phone`.
6. Pulsa **Execute**. La respuesta SSE aparece en el panel de resultados de Swagger, con los eventos `module`, `face`, `phase`, `result` y `complete`.

Comprobaciones rápidas:

- Salud: `http://127.0.0.1:8000/api/health`
- Raíz: `http://127.0.0.1:8000/`

Si quieres abrirlo desde **otra** computadora en la misma red Wi-Fi, usa la IP local del teléfono (por ejemplo `http://192.168.1.20:8000/docs`); `--host 0.0.0.0` ya permite esa conexión. Para ver la IP del teléfono puedes usar `ifconfig` o `ip addr` según lo que tengas instalado.

> Nota: el frontend ya consume este backend (CORS habilitado para `http://127.0.0.1:8080`, `http://127.0.0.1:8000` y `https://fredysilvagean12-dot.github.io`). Lo más fiable es abrir la interfaz servida en local (`http://127.0.0.1:8080`) con el backend encendido. Desde GitHub Pages (HTTPS) el navegador puede aplicar restricciones de contenido mixto o de red privada al llamar a `http://127.0.0.1:8000`; en ese caso usa la interfaz local. Swagger (`/docs`) sigue disponible para probar la API directamente.

### 7.4 Ejemplo con curl

```bash
curl -N -X POST http://127.0.0.1:8000/api/search/stream \
  -F "image=@retrato.jpg" \
  -F "name=Ana Pérez" \
  -F "email=ana.perez@example.com" \
  -F "phone=+51999999999"
```

---

## 8. Pruebas y verificación

Backend:

```bash
cd /data/data/com.termux/files/home/osint/backend
.venv/bin/python -m pytest -q
# 51 passed
```

Cobertura de las pruebas:

- Ranking, niveles de coincidencia, certeza progresiva, bonificaciones, penalización de homónimos y deduplicación de URLs.
- Correlación de pistas por perfil, handle y alias entre plataformas.
- Extracción de alias desde nombre y correo.
- Parser de resultados de DuckDuckGo y SerpApi dirigido con miniaturas.
- Parseo de Google Lens/Yandex.
- Matching facial con dobles y fusión de pistas.
- Flujo SSE completo de la API, validación de imagen y errores HTTP.

Frontend: verificado con jsdom (acordeón, validaciones, progreso, orden de tarjetas, búsqueda solo con foto y reinicio).

CI: el workflow **Build y despliegue web** está en verde; publica Pages y ejecuta el job de backend.

---

## 9. Despliegue y CI

- Repositorio: [github.com/fredysilvagean12-dot/osint](https://github.com/fredysilvagean12-dot/osint)
- Demo: [fredysilvagean12-dot.github.io/osint](https://fredysilvagean12-dot.github.io/osint/)
- Cada push a `main` ejecuta `.github/workflows/build.yml` y `.github/workflows/deploy-modal.yml`.
- Job web: valida JavaScript, prepara `dist/`, genera `rastro-web.zip` y lo sube como artefacto descargable.
- Job backend: instala `backend/requirements-dev.txt` y corre `pytest` con Python 3.11.
- Job deploy: publica `dist/` en GitHub Pages.
- El ZIP queda disponible en la pestaña **Actions** del repositorio.

### 9.1 SearXNG privado en Modal

- `modal_searxng.py` instala SearXNG desde su código oficial en `debian_slim` y lo expone como `@modal.web_server`.
- SearXNG escucha solo en `127.0.0.1:8081`; `backend/app/searxng_proxy.py` expone el puerto 8080 y exige `Authorization: Bearer <RASTRO_SEARXNG_BEARER_TOKEN>`. La raíz `/` responde `200` sin token para el healthcheck de Modal.
- `searxng/settings.yml`: `format=json` habilitado, limiter desactivado y logs en `WARNING`.
- Endpoint: `https://fredysilvagean12--osint-searxng-private-searxng.us-east.modal.run`.
- El token vive en el secreto de GitHub `RASTRO_SEARXNG_BEARER_TOKEN` y en los secretos de Modal `searxng-secrets` y `osint-secrets`.
- Escala a cero sin tráfico: el arranque en frío ronda 1-2 minutos, así que la primera búsqueda tras inactividad puede no aportar resultados SearXNG (el backend sigue usando DuckDuckGo).

Esta entrega es una aplicación web, no una app Android nativa, por lo que el pipeline no genera APK/AAB. Si se necesita distribución Android, habría que envolver el frontend con Capacitor y añadir un job de Gradle.

---

## 10. Privacidad, límites y uso responsable

- Las imágenes y los resultados viven solo en memoria durante la petición; no hay base de datos ni almacenamiento.
- Las descargas remotas tienen límite de tamaño, solo HTTP(S) y bloqueo de IPs privadas o reservadas (anti-SSRF).
- No se sondean buzones SMTP ni se intenta acceder a cuentas privadas.
- La carga a Yandex (`RASTRO_ENABLE_YANDEX_UPLOAD=true`) envía la imagen a un tercero; está desactivada por defecto en el código y solo se activa bajo decisión del usuario.
- La detección facial puede fallar con poca luz, ángulos extremos, imágenes grupales o ilustraciones.
- Respeta los términos de servicio y límites de tasa de cada proveedor, así como la legislación de tu jurisdicción.

---

## 11. Documentación adicional

- [`backend/README.md`](backend/README.md): API, eventos SSE, módulos, proveedores, variables de entorno y notas del pipeline facial.
- [`REPORTE_PROYECTO.md`](REPORTE_PROYECTO.md): reporte de construcción y decisiones de diseño.
- [`ESTADO.md`](ESTADO.md): estado actual y siguiente paso exacto.

---

## 12. Estado actual

- Frontend completo, publicado y conectado al backend desplegado en Modal por SSE.
- Backend completo, con 51 pruebas superadas.
- Búsqueda inversa real con subida temporal + Google Lens (SerpApi), probada de extremo a extremo.
- InsightFace activo con `buffalo_l` en Modal (y `buffalo_s` en Termux local): misma foto 100 %, personas distintas 0 %.
- Índice de certeza progresivo visible en la síntesis y en cada tarjeta: sube de base → alta → máxima al cruzar foto, nombre/alias, correo y teléfono.
- Pendiente opcional: configurar `RASTRO_SERPER_API_KEY`/`RASTRO_GITHUB_TOKEN` y conectar más fuentes de registros públicos.
