from __future__ import annotations

import asyncio
import hashlib
import logging

import httpx

from .config import Settings
from .face import FaceEngine, FaceSignature
from .images import fetch_public_image
from .models import Candidate, MatchResult
from .ranking import combined_confidence, level_for

logger = logging.getLogger(__name__)


def stable_id(*parts: str) -> str:
    raw = "|".join(parts).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:12]


class FaceMatcher:
    """Compara la cara subida contra las fotos de perfil de los candidatos."""

    def __init__(self, face: FaceEngine, http: httpx.AsyncClient, settings: Settings) -> None:
        self.face = face
        self.http = http
        self.settings = settings

    async def enrich(
        self,
        reference: FaceSignature,
        candidates: list[Candidate],
    ) -> list[MatchResult]:
        semaphore = asyncio.Semaphore(max(1, self.settings.face_concurrency))

        async def evaluate(candidate: Candidate) -> MatchResult:
            similarity: float | None = None

            if reference.embedding is not None and candidate.image_url:
                async with semaphore:
                    try:
                        image = await fetch_public_image(
                            self.http,
                            candidate.image_url,
                            max_bytes=self.settings.max_remote_image_bytes,
                            user_agent=self.settings.user_agent,
                        )
                        if image:
                            similarity = await self.face.compare(reference, image)
                    except Exception as exc:  # una imagen rota no debe tumbar la búsqueda
                        logger.info("No se pudo comparar la imagen de %s: %s", candidate.platform, type(exc).__name__)

            clues = set(candidate.matched_clues)
            if similarity is not None and similarity >= self.settings.face_match_threshold:
                clues.add("rostro")

            confidence = combined_confidence(similarity, clues)
            return MatchResult(
                id=stable_id(candidate.source, candidate.url, candidate.title),
                source=candidate.source,
                platform=candidate.platform,
                title=candidate.title,
                url=candidate.url,
                snippet=candidate.snippet or None,
                image_url=candidate.image_url,
                similarity=round(similarity, 1) if similarity is not None else 0.0,
                confidence=confidence,
                match_level=level_for(confidence),
                matched_clues=sorted(clues),
                metadata={**candidate.metadata, "face_compared": similarity is not None},
            )

        return list(await asyncio.gather(*(evaluate(candidate) for candidate in candidates)))
