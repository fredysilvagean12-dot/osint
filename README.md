# Rastro · Panel OSINT

Aplicación web en español para consolidar pistas de fuentes abiertas:

- **Frontend** estático (HTML, CSS y JavaScript vanilla) con carga de foto, pistas opcionales, progreso de cinco motores, síntesis de hallazgos y tarjetas responsive.
- **Backend** en **FastAPI + asyncio** que ejecuta los módulos en paralelo, detecta y compara rostros con **InsightFace/OpenCV** (si están instalados) y transmite los resultados ordenados por **SSE**.

Repositorio: [github.com/fredysilvagean12-dot/osint](https://github.com/fredysilvagean12-dot/osint)

> Proyecto demostrativo de investigación en fuentes públicas. No garantiza identidades: un porcentaje de similitud es una pista, no una prueba. No se accede a cuentas privadas ni se eluden autenticaciones.

---

## 1. Qué incluye

| Parte | Descripción |
| --- | --- |
| `index.html` | Pantalla principal: formulario (40 %) y panel de resultados (60 %). |
| `css/styles.css` | Sistema de diseño luminoso (`#F8FAFC`, tarjetas blancas, acento `#2563EB`) y responsive. |
| `js/app.js` | Carga/previsualización de foto, acordeón, progreso simulado de 5 motores, síntesis y tarjetas ordenadas por relevancia. |
| `backend/` | API FastAPI, módulos OSINT async, SSE, pipeline facial y pruebas. |
| `.github/workflows/build.yml` | Validación del frontend, ZIP descargable, despliegue a GitHub Pages y pruebas del backend. |

El frontend funciona solo, sin backend. El backend puede probarse con `curl` o desde cualquier cliente SSE.

## 2. Arquitectura

```
osint/
├── index.html
├── css/
│   └── styles.css
├── js/
│   └── app.js
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes.py
│   │   ├── config.py
│   │   ├── models.py
│   │   ├── search.py
│   │   ├── face.py
│   │   ├── matching.py
│   │   ├── ranking.py
│   │   ├── images.py
│   │   ├── websearch.py
│   │   ├── aliases.py
│   │   └── modules/
│   │       ├── base.py
│   │       ├── reverse_image.py
│   │       ├── social.py
│   │       ├── email_lookup.py
│   │       ├── phone_lookup.py
│   │       └── web_lookup.py
│   ├── tests/
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── requirements-ml.txt
│   └── README.md
├── REPORTE_PROYECTO.md
├── ESTADO.md
└── README.md
```

## 3. Herramientas y librerías

**Frontend**

- HTML5 semántico, CSS3 (Grid/Flexbox, custom properties, gradientes cónicos) y JavaScript moderno sin frameworks.
- Iconos SVG inline propios.
- Verificación de interacciones con **jsdom** durante el desarrollo.

**Backend**

- **Python 3.11+**, **FastAPI**, **Uvicorn**, **asyncio**.
- **httpx** para llamadas HTTP async.
- **python-multipart** para `multipart/form-data`; **python-dotenv** para `.env`.
- **dnspython** (MX), **phonenumbers** (validación telefónica).
- Opcional: **numpy**, **OpenCV**, **InsightFace**, **ONNX Runtime** para detección/embeddings faciales.
- **pytest** para pruebas.

## 4. Cómo ejecutarlo

### Frontend

```bash
cd /data/data/com.termux/files/home/osint
python3 -m http.server 8080
```

Abrir `http://localhost:8080`.

### Backend

```bash
cd /data/data/com.termux/files/home/osint/backend
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
# Opcional, para comparación facial real (Linux/macOS):
pip install -r requirements-ml.txt

cp .env.example .env        # opcional
uvicorn app.main:app --reload --port 8000
```

- API: `http://127.0.0.1:8000`
- Documentación: `http://127.0.0.1:8000/docs`
- Salud: `GET /api/health`
- Búsqueda SSE: `POST /api/search/stream`

Ejemplo:

```bash
curl -N -X POST http://127.0.0.1:8000/api/search/stream \
  -F "image=@retrato.jpg" \
  -F "name=Ana Pérez" \
  -F "email=ana.perez@example.com" \
  -F "phone=+51999999999"
```

Sin claves de API externas el backend sigue funcionando con búsqueda web abierta (DuckDuckGo HTML), validaciones DNS/teléfono y perfiles públicos como Gravatar o GitHub. Google Lens requiere `RASTRO_SERPAPI_KEY` y una URL pública de la imagen.

## 5. Pruebas

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

Resultado local: **18 pruebas superadas** (ranking, alias, parser web, imagen inversa, matching facial y flujo SSE completo).

## 6. Despliegue

- Cada push a `main` ejecuta `.github/workflows/build.yml`.
- El job web valida JavaScript, genera `rastro-web.zip` y publica GitHub Pages.
- El job de backend instala `backend/requirements-dev.txt` y ejecuta `pytest`.
- El artefacto web queda descargable desde la pestaña **Actions** del repositorio.

## 7. Privacidad y uso responsable

- La foto no se almacena; se procesa en memoria durante la petición.
- No se sondean buzones SMTP ni se intenta entrar en cuentas privadas.
- Las descargas remotas tienen límite de tamaño y bloqueo de hosts privados (anti-SSRF).
- La carga opcional a Yandex está desactivada por defecto porque envía la imagen a un tercero.
- Respeta los términos de servicio, límites de tasa y la legislación aplicable en tu jurisdicción.

## 8. Documentación adicional

- [`backend/README.md`](backend/README.md): API, eventos SSE, módulos, proveedores y variables de entorno.
- [`REPORTE_PROYECTO.md`](REPORTE_PROYECTO.md): reporte de construcción y decisiones de diseño.
- [`ESTADO.md`](ESTADO.md): estado actual y siguiente paso.
