from __future__ import annotations

import base64

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def make_client() -> TestClient:
    return TestClient(create_app(Settings(offline=True)))


def test_health():
    with make_client() as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["offline"] is True
        assert set(payload["modules"]) == {"reverse_image", "social", "email", "phone", "web"}


def test_stream_offline_emits_sse_events():
    with make_client() as client:
        response = client.post(
            "/api/search/stream",
            files={"image": ("face.png", PNG_1X1, "image/png")},
            data={
                "name": "Ana Pérez",
                "email": "ana.perez@example.com",
                "phone": "+51999999999",
            },
        )

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        body = response.text
        assert "event: session" in body
        assert "event: plan" in body
        assert body.count("event: module") == 10
        assert "event: cross" in body
        assert "event: face" in body
        assert "event: phase" in body
        assert "event: complete" in body
        assert "event: result" not in body


def test_stream_rejects_non_image():
    with make_client() as client:
        response = client.post(
            "/api/search/stream",
            files={"image": ("nota.txt", b"hola", "text/plain")},
        )
        assert response.status_code == 415


def test_stream_rejects_empty_file():
    with make_client() as client:
        response = client.post(
            "/api/search/stream",
            files={"image": ("vacia.png", b"", "image/png")},
        )
        assert response.status_code == 400


def test_stream_requires_image():
    with make_client() as client:
        response = client.post("/api/search/stream", data={"name": "Ana"})
        assert response.status_code == 422
