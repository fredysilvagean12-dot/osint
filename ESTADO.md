# ESTADO

## Lo completado

- **Subida de fotos sin ImgBB:** `backend/app/uploader.py` usa **catbox.moe** como host principal y **0x0.st** como respaldo, sin claves ni dependencias nuevas. Catbox fue probado desde la red móvil y devuelve URL pública (`https://files.catbox.moe/...`). 0x0.st tiene las subidas desactivadas temporalmente por el propio servicio, pero el fallback está implementado.
- **InsightFace activo en Termux (Android ARM64):**
  - Paquetes nativos: `python-numpy`, `python-onnxruntime`, `opencv-python`, `python-scipy`, `python-scikit-image`, `build-essential` (desde los repos de Termux y TUR).
  - `insightface 2.2` instalado con `pip install --no-deps` y dependencias puras (`tqdm`, `requests`, `cython`).
  - `onnx_compat.py`: como no hay paquete `onnx` en Termux y compilarlo tarda más de una hora, se expone su API de metadatos sobre `onnxruntime`.
  - Modelo **`buffalo_s`** descargado en `~/.insightface/models/buffalo_s` (124 MB) y detección a `320×320` para el CPU del teléfono.
  - Verificado con imágenes reales: Lena vs Lena = **100 %**, Lena vs Messi = **0 %**, embedding de 512 dimensiones.
- **Prueba real completa:** búsqueda con foto → catbox → Google Lens vía SerpApi (6 coincidencias) → rostro detectado con InsightFace → **13 resultados ordenados por similitud en 10,3 s**.
- **Servidores reiniciados:** backend en `http://127.0.0.1:8000` y frontend en `http://127.0.0.1:8080`. `/api/health` confirma `face_engine: "insightface"`, `providers.serpapi_google_lens: true` e `image_upload: true`.
- **21 pruebas superadas** con pytest.

## Archivos modificados

- `backend/app/uploader.py` — catbox.moe + 0x0.st (reemplaza ImgBB).
- `backend/app/onnx_compat.py` — nuevo: API mínima de `onnx` sobre onnxruntime.
- `backend/app/face.py` — shim de onnx, `allowed_modules=["detection","recognition"]` y `static_shape_sessions=False`.
- `backend/app/config.py` y `backend/app/modules/reverse_image.py` — endpoints de subida y uso del nuevo uploader.
- `backend/app/routes.py` — `/api/health` muestra `image_upload`, `image_hosts` y el motor facial.
- `backend/tests/test_uploader.py` — 3 pruebas de catbox, fallback y fallo total.
- `backend/.env` (no versionado) — `RASTRO_INSIGHTFACE_MODEL=buffalo_s`, `RASTRO_INSIGHTFACE_DET_SIZE=320`, `RASTRO_SERPAPI_KEY`.
- `backend/.env.example`, `README.md`, `backend/README.md`, `REPORTE_PROYECTO.md`, `ESTADO.md` y `requirements-ml.txt` — documentación actualizada.

## Siguiente paso exacto

1. Abrir `http://127.0.0.1:8080` en el navegador del teléfono y hacer una búsqueda con una foto real: la píldora debe decir **Conectado**.
2. Opcional: subir a `buffalo_l` (más preciso, ~326 MB y más lento en CPU) cambiando `RASTRO_INSIGHTFACE_MODEL=buffalo_l` en `backend/.env` y reiniciando el backend.
3. Opcional: registrar `RASTRO_SERPER_API_KEY` o `RASTRO_GITHUB_TOKEN` para mejorar la búsqueda web y los límites de GitHub.
