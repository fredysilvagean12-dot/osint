# Reporte del Proyecto · Rastro

Aplicación web OSINT con panel de resultados en tiempo real y **backend FastAPI + asyncio** que ejecuta cinco módulos en paralelo, compara rostros con InsightFace/OpenCV (cuando el entorno lo permite) y transmite por SSE.

Repositorio: [github.com/fredysilvagean12-dot/osint](https://github.com/fredysilvagean12-dot/osint)

---

## 1. Resumen de creación

### Fase 1 · Frontend

1. Se creó `index.html` con la pantalla completa: cabecera, formulario de búsqueda, progreso, síntesis y resultados. Los iconos son un sprite SVG propio.
2. En `css/styles.css` se definieron tokens (`#F8FAFC`, tarjetas blancas, acento `#2563EB`, verde para coincidencias), sombras suaves y el layout 40/60 con `grid-template-columns: minmax(0, 2fr) minmax(0, 3fr)`.
3. En `js/app.js` se implementaron carga por clic/arrastre, vista previa, acordeón accesible, validación, simulación de cinco motores con progreso, síntesis, tarjetas ordenadas y reinicio.
4. Se verificó el frontend con `jsdom`: acordeón, validaciones, rastreo al 100 %, ocho tarjetas ordenadas y flujo solo con foto.
5. Se conectó el frontend con el backend: comprobación de `GET /api/health` al cargar (píldora **Conectado** / **Modo demostración**) y consumo real de `POST /api/search/stream` por SSE con `fetch` + `ReadableStream`, pintando resultados del servidor con enlace, título, miniatura y nivel de coincidencia.

### Fase 2 · Backend

1. Se creó una app **FastAPI** modular con `create_app()`, `lifespan`, CORS, configuración por variables `RASTRO_*` y documentación automática en `/docs`.
2. Se definieron `SearchContext`, `BaseModule`, `ModuleOutcome` y `MatchResult` para separar entrada, módulos, candidatos y resultados finales.
3. Se implementaron los cinco módulos async:
   - búsqueda inversa (Google Lens vía SerpApi / Yandex),
   - nombre y alias en redes (GitHub API + dorks),
   - verificación de correo y alias (MX, desechables, Gravatar, GitHub),
   - validación y búsqueda de teléfono (`phonenumbers` + dorks),
   - dorks de web abierta y registros públicos.
4. `SearchOrchestrator` ejecuta los módulos con `asyncio.gather` implícito vía tareas, con timeout por módulo, cola de eventos, heartbeats y cancelación limpia. Emite estados en vivo y, al final, los resultados globalmente ordenados.
5. `FaceEngine` usa InsightFace (`buffalo_l`) y OpenCV para detectar la cara de mayor área, generar embeddings 512-D normalizados y comparar por similitud coseno. Si faltan dependencias, degrada a detección OpenCV o a modo sin rostro sin romper la búsqueda.
6. `FaceMatcher` descarga las fotos de perfil de los candidatos con protección anti-SSRF, límite de tamaño y concurrencia controlada; luego puntúa, deduplica y ordena.
7. Se añadió la búsqueda inversa real: la foto se sube a un host temporal (**catbox.moe** y respaldos **pomf.lain.la**, **qu.ax**, **tmpfiles.org**, **0x0.st**) para obtener una URL pública verificada y se consulta **Google Lens vía SerpApi**; los resultados se estructuran con enlace, título, miniatura y nivel de coincidencia. También se amplió CORS para el frontend local y GitHub Pages.
8. Se activó **InsightFace** en Termux/Android ARM64 con paquetes nativos (`python-numpy`, `python-onnxruntime`, `opencv-python`, `python-scipy`, `python-scikit-image`), `insightface 2.2` sin recompilar y el modelo `buffalo_s`. Como Termux no tiene el paquete `onnx`, `app/onnx_compat.py` expone su API de metadatos sobre onnxruntime.
9. Se añadieron 51 pruebas (ranking, certeza, correlación, alias, parser de DuckDuckGo, proveedores inversos, subida de imagen, matching, websearch, proxy SearXNG y flujo SSE de la API) y un job de backend en GitHub Actions.

### Decisiones de diseño

- Estética SaaS minimalista y luminosa, con el azul reservado a acciones y datos vivos, y verde para pistas coincidentes.
- Los estados inicial, cargando, completado y error están cubiertos visualmente.
- El backend no persiste imágenes ni resultados: todo vive en memoria durante la petición.
- Los proveedores externos son opcionales; sin claves se usan fuentes públicas abiertas y validaciones locales/DNS.
- La comparación facial es opcional y explícita: nunca se inventa un porcentaje si no se pudo comparar.

> **Alcance:** el frontend se conecta al backend local y muestra resultados reales cuando el servidor responde; si está apagado, usa datos simulados de demostración. El backend ejecuta búsquedas y validaciones sobre fuentes públicas, pero sus hallazgos son indicios, no verificación de identidad. No se accede a cuentas privadas ni se eluden autenticaciones.

---

## 2. Arquitectura y carpetas

```
osint/
├── index.html                    Pantalla principal y sprite SVG
├── css/styles.css                Diseño, componentes y responsive
├── js/app.js                     Interacción y simulación del frontend
├── backend/
│   ├── app/
│   │   ├── main.py               App FastAPI, lifespan y CORS
│   │   ├── routes.py             /api/health y /api/search/stream
│   │   ├── config.py             Settings desde RASTRO_*
│   │   ├── models.py             Contratos internos y de respuesta
│   │   ├── search.py             Orquestación asyncio + SSE
│   │   ├── face.py               InsightFace/OpenCV y similitud facial
│   │   ├── matching.py           Comparación cara ↔ fotos candidatas
│   │   ├── ranking.py            Certeza progresiva, puntuación y orden
│   │   ├── correlation.py        Cruce de pistas por perfil, handle y alias
│   │   ├── images.py             Sniffing, límites y anti-SSRF
│   │   ├── uploader.py           Subida temporal de la foto (catbox.moe / 0x0.st)
│   │   ├── onnx_compat.py        Metadatos de onnx sobre onnxruntime
│   │   ├── websearch.py          Serper.dev, DuckDuckGo HTML, SearXNG y SerpApi
│   │   ├── searxng_proxy.py       Proxy Bearer del SearXNG privado
│   │   ├── aliases.py            Variantes de alias
│   │   └── modules/              Cinco módulos OSINT async
│   ├── tests/                    51 pruebas
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── requirements-ml.txt
│   └── README.md
├── searxng/                      settings.yml y entrypoint para Modal
├── modal_app.py                  Backend FastAPI desplegado en Modal
├── modal_searxng.py              SearXNG privado + proxy Bearer en Modal
├── Dockerfile                    Imagen alternativa para un Space (puerto 7860)
├── .github/workflows/
│   ├── build.yml                 Web + pruebas de backend + Pages
│   └── deploy-modal.yml          Despliegue del backend y SearXNG en Modal
├── README.md
├── REPORTE_PROYECTO.md
└── ESTADO.md
```

---

## 3. Códigos y librerías utilizadas

**Frontend:** HTML5, CSS3 (Grid, Flexbox, custom properties, gradientes cónicos), JavaScript ES2020+ sin frameworks, SVG inline. Pruebas con jsdom.

**Backend:** Python 3.11+, FastAPI, Uvicorn, asyncio, httpx, python-multipart, python-dotenv, dnspython, phonenumbers. Opcional: numpy, OpenCV, InsightFace, ONNX Runtime. Pruebas: pytest.

**Despliegue:** Modal (backend y SearXNG privado con proxy Bearer), GitHub Actions y GitHub Pages.

**Fragmentos clave:**

Relación 40/60 y adaptación móvil:

```css
.workspace {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: 24px;
}
@media (max-width: 900px) {
  .workspace { grid-template-columns: 1fr; }
}
```

Anillo de similitud:

```css
.score-ring {
  background: conic-gradient(var(--primary) calc(var(--score) * 1%), var(--border) 0);
}
```

Ejecución paralela y timeout por módulo:

```python
outcome = await asyncio.wait_for(
    module.run(context),
    timeout=self.settings.module_timeout,
)
```

SSE:

```python
def sse_event(event: str, payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {data}\n\n"
```

Calibración de similitud facial:

```python
normalized = max(0.0, min(1.0, (cosine - 0.1) / 0.7))
percentage = round(normalized * 100, 1)
```

**Pantalla y orientación:** es una aplicación web de utilidad; se mantiene en orientación vertical natural, sin pantalla completa inmersiva y sin ocultar barras del sistema. Usa `viewport-fit=cover` y `env(safe-area-inset-*)` para respetar las áreas seguras.

**Entrega en la nube:** al ser una aplicación web (no Android nativa), el pipeline publica el sitio en GitHub Pages y un `rastro-web.zip` descargable en lugar de APK/AAB; además ejecuta las pruebas del backend. Si se requiere Android, el siguiente paso sería envolverla con Capacitor y añadir Gradle.

---

## 4. Guía de uso y compilación

**Frontend:**

```bash
cd /data/data/com.termux/files/home/osint
python3 -m http.server 8080
# http://localhost:8080
```

**Backend:**

```bash
cd /data/data/com.termux/files/home/osint/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# Opcional para comparación facial real:
pip install -r requirements-ml.txt
uvicorn app.main:app --reload --port 8000
```

- Docs: `http://127.0.0.1:8000/docs`
- Salud: `GET /api/health`
- Stream: `POST /api/search/stream` (`multipart/form-data`)

Para la búsqueda inversa real, copia `backend/.env.example` a `backend/.env` y configura:

```env
RASTRO_SERPAPI_KEY=...          # https://serpapi.com/manage-api-key
RASTRO_INSIGHTFACE_MODEL=buffalo_s
RASTRO_INSIGHTFACE_DET_SIZE=320
# La subida de la foto usa catbox.moe / 0x0.st: no requiere clave.
```

Dependencias nativas en Termux para el motor facial:

```bash
pkg install -y python-numpy python-onnxruntime opencv-python python-scipy \
  python-scikit-image build-essential x11-repo
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements.txt cython tqdm requests
.venv/bin/pip install --no-deps --no-build-isolation insightface
```

El frontend se abre en `http://127.0.0.1:8080` con el backend encendido; la píldora superior indica **Conectado**.

Ejemplo:

```bash
curl -N -X POST http://127.0.0.1:8000/api/search/stream \
  -F "image=@retrato.jpg" \
  -F "name=Ana Pérez" \
  -F "email=ana.perez@example.com" \
  -F "phone=+51999999999"
```

**Pruebas:**

```bash
cd backend
pip install -r requirements-dev.txt
pytest
# 51 passed
```

**Publicación:** el repositorio está versionado con Git y se publica en GitHub. Cada push a `main` ejecuta el workflow **Build y despliegue web**: valida el frontend, genera el ZIP, publica Pages y corre las pruebas del backend. El artefacto descargable queda en la pestaña **Actions**.

**Repositorio:** [github.com/fredysilvagean12-dot/osint](https://github.com/fredysilvagean12-dot/osint)

---

*Interfaz conectada al backend local (con modo demostración de reserva) para investigación en fuentes públicas. Los hallazgos no representan prueba de identidad.*
