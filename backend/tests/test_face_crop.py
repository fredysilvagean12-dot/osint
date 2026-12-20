from __future__ import annotations

import base64

import numpy as np
import pytest
from unittest import mock

from app.config import Settings
from app.face import FaceEngine


def _make_image_bytes(width: int = 200, height: int = 200) -> bytes:
    image = np.zeros((height, width, 3), dtype=np.uint8)
    ok, encoded = _cv2_encode(image)
    return encoded.tobytes()


def _cv2_encode(image):
    import cv2

    ok, encoded = cv2.imencode(".jpg", image)
    return ok, encoded


def test_crop_face_returns_recode_of_main_face_with_margin():
    engine = FaceEngine(Settings(enable_face_engine=True))

    # No hay rostros según detección OpenCV; forzamos un bbox manual.
    with mock.patch.object(engine, "_detect_opencv", return_value=[(10, 10, 50, 50)]), \
         mock.patch.object(engine, "_get_app", side_effect=RuntimeError):
        image_bytes = _make_image_bytes(200, 200)
        crop = engine.crop_face(image_bytes)

    assert crop is not None
    # El recorte debe ser una imagen JPEG (firma de JPEG)
    assert crop[:2] == b"\xff\xd8"
    assert crop[2:4] == b"\xff\xe0"


def test_crop_face_none_when_no_face_detected():
    engine = FaceEngine(Settings(enable_face_engine=True))

    with mock.patch.object(engine, "_detect_opencv", return_value=[]):
        image_bytes = _make_image_bytes(200, 200)
        crop = engine.crop_face(image_bytes)

    assert crop is None


def test_crop_face_none_when_face_engine_disabled():
    engine = FaceEngine(Settings(enable_face_engine=False))

    image_bytes = _make_image_bytes(200, 200)
    crop = engine.crop_face(image_bytes)

    assert crop is None


def test_crop_face_none_when_image_invalid():
    engine = FaceEngine(Settings(enable_face_engine=True))

    with mock.patch.object(engine, "_detect_opencv", return_value=[(10, 10, 50, 50)]):
        crop = engine.crop_face(b"not-an-image")
    assert crop is None
