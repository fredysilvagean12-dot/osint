# ESTADO

## Lo completado

- **Frontend Rastro** terminado y publicado: layout 40/60 responsive, carga de foto con vista previa y arrastre, pistas opcionales, progreso de 5 motores, síntesis de hallazgos y tarjetas ordenadas con insignias verdes.
- **Backend FastAPI** terminado: SSE en `POST /api/search/stream`, salud en `/api/health`, CORS, límites de imagen y cancelación limpia.
- **Cinco módulos async en paralelo:** búsqueda inversa (Google Lens/Yandex), nombre/alias en redes, correo y alias, teléfono y web abierta/registros públicos.
- **Pipeline facial:** InsightFace + OpenCV con similitud coseno, fallback OpenCV y modo degradado sin dependencias ML; descarga de imágenes con anti-SSRF.
- **Ranking:** similitud facial, confianza combinada, nivel de coincidencia, deduplicación y orden final.
- **18 pruebas superadas** con pytest y CI en verde.
- **README.md principal actualizado** con el reporte completo del proyecto (frontend + backend).
- **`backend/.env` local creado** con `RASTRO_ENABLE_YANDEX_UPLOAD=true` (excluido de Git).
- **`backend/.venv` creado** e instaladas las dependencias básicas de `backend/requirements.txt`.

## Archivos modificados

- `README.md` — reescrito con el reporte completo del proyecto.
- `ESTADO.md` — actualizado.
- `backend/.env` — creado en local (ignorado por Git).
- `backend/.venv/` — creado en local (ignorado por Git).

## Siguiente paso exacto

1. Encender el backend con:
   ```bash
   cd /data/data/com.termux/files/home/osint/backend && source .venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```
2. Abrir `http://127.0.0.1:8000/docs` en el navegador del teléfono, desplegar `POST /api/search/stream`, pulsar **Try it out**, elegir una foto de la galería y ejecutar.
3. Opcional: instalar `requirements-ml.txt` en un entorno Linux compatible para habilitar la comparación facial real con InsightFace.
