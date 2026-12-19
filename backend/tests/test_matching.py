from __future__ import annotations

import asyncio

from app.config import Settings
from app.face import FaceSignature
from app.matching import FaceMatcher
from app.models import Candidate


class DummyFaceEngine:
    async def compare(self, reference, candidate_image):
        assert reference.embedding is not None
        assert candidate_image == b"fake-image"
        return 96.0


async def fake_fetch(*args, **kwargs):
    return b"fake-image"


def test_matcher_enriquece_con_rostro(monkeypatch):
    monkeypatch.setattr("app.matching.fetch_public_image", fake_fetch)

    candidate = Candidate(
        source="social",
        platform="LinkedIn",
        title="Ana Pérez",
        url="https://example.com/ana",
        image_url="https://images.example.com/ana.jpg",
        matched_clues={"nombre"},
    )

    matcher = FaceMatcher(DummyFaceEngine(), None, Settings(offline=True))
    results = asyncio.run(matcher.enrich(FaceSignature(embedding=object()), [candidate]))

    assert len(results) == 1
    result = results[0]
    assert result.similarity == 96.0
    assert "rostro" in result.matched_clues
    assert result.match_level.value == "muy_alta"
    assert result.metadata["face_compared"] is True
