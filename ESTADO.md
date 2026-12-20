# ESTADO

## Lo completado

- **Backend desplegado en Modal:** `modal_app.py` sirve la app FastAPI de `backend/` con `@modal.asgi_app()` en
  `https://fredysilvagean12--osint-backend-fastapi-app.us-east.modal.run` (imagen Python 3.11 con
  `buffalo_l` pre-descargado y secretos `osint-secrets`).
- **Diagnóstico del "0 resultados":** el motor facial y Lens sí funcionaban; lo que fallaba era la subida de la
  imagen. Desde la IP de Modal:
  - `catbox.moe` responde **HTTP 412** (bloquea la IP del datacenter).
  - `0x0.st` tiene las subidas desactivadas a nivel global.
  - `tmpfiles.org` acepta la subida, pero su enlace directo redirige a una **página HTML**, así que Google Lens
    no recibe una imagen.
- **Solución aplicada:**
  - `uploader.py` prueba `catbox` → `pomf.lain.la` → `qu.ax` → `tmpfiles` → `0x0`, con timeout de 30 s por subida.
  - Antes de usar la URL se hace una petición de verificación: solo se acepta si responde `200/206` con
    `Content-Type: image/*`.
  - El evento SSE de `reverse_image` ahora incluye `face_cropped` y `upload_attempts` (host y error de cada intento).
  - `face.py` amplía el margen del recorte facial de **18 % a 42 %** (pelo y hombros, sin torso).
- **Verificado en producción:** búsqueda con Lena → host `pomf`, rostro detectado (`insightface`), Google Lens
  devolvió **6 resultados** ordenados (100 % de similitud) en ~15 s.

## Archivos modificados

- `backend/app/uploader.py` — múltiples hosts, verificación de URL de imagen y diagnóstico por intento.
- `backend/app/config.py` — endpoints configurables de pomf, qu.ax y tmpfiles.
- `backend/app/routes.py` — `/api/health` lista los hosts reales.
- `backend/app/modules/reverse_image.py` — meta con `face_cropped` y `upload_attempts`.
- `backend/app/face.py` — margen del recorte facial al 42 %.
- `backend/tests/test_uploader.py` — pruebas de respaldos, verificación y orden de hosts.
- `README.md`, `REPORTE_PROYECTO.md` y `ESTADO.md` — documentación.

## Siguiente paso exacto

1. Volver a probar la web (`https://fredysilvagean12-dot.github.io/osint/`) con la foto original.
2. Si Lens sigue sin coincidencias, revisar en el evento `reverse_image` el campo `upload_attempts` y el
   `image_host`; si hay host `ok`, el problema sería del recorte o de la propia imagen.
