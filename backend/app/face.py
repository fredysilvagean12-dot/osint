from __future__ import annotations

import asyncio
import importlib.util
import sys
import threading
from dataclasses import dataclass
from typing import Any

from .config import Settings
from .ranking import cosine_to_percent


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ModuleNotFoundError, ValueError):
        return False


def _ensure_onnx() -> None:
    """Registra la capa de compatibilidad si el paquete real `onnx` no existe.

    En Termux no hay paquete `onnx`; InsightFace solo lo usa para leer
    metadatos de los modelos y `onnxruntime` puede aportarlos.
    """

    if "onnx" in sys.modules:
        return
    try:
        import onnx  # noqa: F401
    except ImportError:
        from . import onnx_compat

        sys.modules["onnx"] = onnx_compat


@dataclass(slots=True)
class FaceSignature:
    embedding: Any | None = None
    bbox: list[float] | None = None
    det_score: float | None = None
    faces_detected: int = 0
    engine: str = "unavailable"

    @property
    def detected(self) -> bool:
        return self.faces_detected > 0


class FaceEngine:
    """Detección y embeddings faciales.

    - Con `insightface` + `opencv` + `numpy` instalados: detección y embedding
      512-D normalizado listo para comparar por similitud coseno.
    - Solo con OpenCV: detección de rostro (Haar cascade), sin embedding.
    - Sin dependencias: modo degradado; el resto de la búsqueda sigue funcionando.

    El modelo de InsightFace se carga de forma perezosa y en un hilo aparte para
    no bloquear el event loop.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._app: Any | None = None
        self._model_lock = threading.Lock()
        self._cascade: Any | None = None

    @property
    def status(self) -> str:
        if not self.settings.enable_face_engine:
            return "disabled"
        if _has_module("insightface") and _has_module("cv2") and _has_module("numpy"):
            return "insightface"
        if _has_module("cv2") and _has_module("numpy"):
            return "opencv"
        return "unavailable"

    async def extract(self, image_bytes: bytes) -> FaceSignature:
        return await asyncio.to_thread(self._extract_sync, image_bytes)

    async def compare(self, reference: FaceSignature, candidate_image: bytes) -> float | None:
        if reference.embedding is None:
            return None
        candidate = await self.extract(candidate_image)
        if candidate.embedding is None:
            return None

        import numpy as np

        left = np.asarray(reference.embedding, dtype=np.float32)
        right = np.asarray(candidate.embedding, dtype=np.float32)
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        if denominator == 0:
            return None
        return cosine_to_percent(float(np.dot(left, right) / denominator))

    # ------------------------------------------------------------------
    # Trabajo síncrono (se ejecuta con asyncio.to_thread)
    # ------------------------------------------------------------------

    def _extract_sync(self, image_bytes: bytes) -> FaceSignature:
        if not self.settings.enable_face_engine:
            return FaceSignature(engine="disabled")

        try:
            import cv2
            import numpy as np
        except ImportError:
            return FaceSignature(engine="unavailable")

        try:
            buffer = np.frombuffer(image_bytes, dtype=np.uint8)
            image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
        except Exception:
            image = None

        if image is None:
            return FaceSignature(engine="opencv")

        if not _has_module("insightface"):
            boxes = self._detect_opencv(cv2, image)
            largest = max(boxes, key=lambda box: box[2] * box[3]) if boxes else None
            return FaceSignature(
                bbox=[float(value) for value in largest] if largest else None,
                faces_detected=len(boxes),
                engine="opencv",
            )

        try:
            app = self._get_app()
            faces = app.get(image)
        except Exception:
            boxes = self._detect_opencv(cv2, image)
            largest = max(boxes, key=lambda box: box[2] * box[3]) if boxes else None
            return FaceSignature(
                bbox=[float(value) for value in largest] if largest else None,
                faces_detected=len(boxes),
                engine="opencv",
            )

        if not faces:
            return FaceSignature(engine="insightface")

        face = max(
            faces,
            key=lambda item: float((item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1])),
        )

        embedding = getattr(face, "normed_embedding", None)
        if embedding is None:
            raw = getattr(face, "embedding", None)
            if raw is not None:
                vector = np.asarray(raw, dtype=np.float32)
                norm = float(np.linalg.norm(vector))
                embedding = vector / norm if norm else None
        else:
            embedding = np.asarray(embedding, dtype=np.float32).copy()

        return FaceSignature(
            embedding=embedding,
            bbox=[float(value) for value in face.bbox],
            det_score=float(face.det_score) if getattr(face, "det_score", None) is not None else None,
            faces_detected=len(faces),
            engine="insightface",
        )

    def _get_app(self) -> Any:
        if self._app is not None:
            return self._app
        with self._model_lock:
            if self._app is None:
                _ensure_onnx()
                from insightface.app import FaceAnalysis

                app = FaceAnalysis(
                    name=self.settings.insightface_model,
                    # Solo detección y reconocimiento: menos memoria y arranque
                    # más rápido en el teléfono.
                    allowed_modules=["detection", "recognition"],
                    # Evita reescribir el grafo ONNX para fijar la resolución:
                    # la sesión dinámica de onnxruntime basta y no necesita el
                    # paquete `onnx` completo.
                    static_shape_sessions=False,
                    providers=["CPUExecutionProvider"],
                )
                size = self.settings.insightface_det_size
                app.prepare(ctx_id=-1, det_size=(size, size))
                self._app = app
        return self._app

    # ------------------------------------------------------------------
    # Recorte facial para búsqueda inversa (solo la cara, no el fondo/ropa)
    # ------------------------------------------------------------------

    def crop_face(self, image_bytes: bytes) -> bytes | None:
        """Devuelve el recorte del rostro principal con un margen del 42 %,
        limitado a los bordes de la imagen, o ``None`` si no se detecta rostro.

        El margen amplio incluye pelo y parte superior de los hombros (sin
        llegar a la ropa llamativa del torso): un recorte demasiado pegado a
        la cara hace que Google Lens no encuentre coincidencias.
        """
        if not self.settings.enable_face_engine:
            return None
        try:
            import cv2
            import numpy as np
        except ImportError:
            return None

        try:
            buffer = np.frombuffer(image_bytes, dtype=np.uint8)
            image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
        except Exception:
            return None

        if image is None:
            return None

        height, width = image.shape[:2]

        if _has_module("insightface"):
            try:
                app = self._get_app()
                faces = app.get(image)
            except Exception:
                faces = []
            if faces:
                face = max(
                    faces,
                    key=lambda item: float((item.bbox[2] - item.bbox[0]) * (item.bbox[3] - item.bbox[1])),
                )
                x1, y1, x2, y2 = [float(value) for value in face.bbox]
            else:
                boxes = self._detect_opencv(cv2, image)
                if not boxes:
                    return None
                x1, y1, w, h = max(boxes, key=lambda box: box[2] * box[3])
                x1, y1, x2, y2 = float(x1), float(y1), float(x1 + w), float(y1 + h)
        else:
            boxes = self._detect_opencv(cv2, image)
            if not boxes:
                return None
            x1, y1, w, h = max(boxes, key=lambda box: box[2] * box[3])
            x1, y1, x2, y2 = float(x1), float(y1), float(x1 + w), float(y1 + h)

        margin = 0.42
        box_w = x2 - x1
        box_h = y2 - y1
        cx1 = max(0.0, x1 - box_w * margin)
        cy1 = max(0.0, y1 - box_h * margin)
        cx2 = min(float(width), x2 + box_w * margin)
        cy2 = min(float(height), y2 + box_h * margin)

        top, left = int(cy1), int(cx1)
        bottom, right = int(cy2), int(cx2)
        if bottom <= top or right <= left:
            return None

        crop = image[top:bottom, left:right]
        if crop.size == 0:
            return None

        ok, encoded = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not ok:
            return None
        return encoded.tobytes()

    def _detect_opencv(self, cv2: Any, image: Any) -> list[tuple[int, int, int, int]]:
        try:
            if self._cascade is None:
                with self._model_lock:
                    if self._cascade is None:
                        path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
                        self._cascade = cv2.CascadeClassifier(path)
            if self._cascade.empty():
                return []
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            boxes = self._cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(40, 40),
            )
            return [tuple(int(value) for value in box) for box in boxes]
        except Exception:
            return []
