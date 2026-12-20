FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=7860

# Dependencias del sistema requeridas por OpenCV, NumPy e InsightFace.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencias Python (backend/requirements.txt incluye fastapi, uvicorn,
# python-multipart, httpx, insightface, onnxruntime, opencv-python-headless,
# onnx, numpy, tqdm y requests).
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Código del backend.
COPY backend ./backend

# Pre-descarga el modelo buffalo_l (alta precisión) durante el build para
# evitar demoras al arrancar el Space.
RUN python - <<'PY'
from insightface.app import FaceAnalysis

app = FaceAnalysis(
    name="buffalo_l",
    allowed_modules=["detection", "recognition"],
    providers=["CPUExecutionProvider"],
)
app.prepare(ctx_id=-1, det_size=(640, 640))
PY

EXPOSE 7860

# Respeta la variable de entorno PORT si existe (por defecto 7860).
CMD ["sh", "-c", "cd /app/backend && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
