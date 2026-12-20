from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class MatchLevel(str, Enum):
    very_high = "muy_alta"
    high = "alta"
    medium = "media"
    low = "baja"


class SearchQuery(BaseModel):
    """Pistas opcionales que acompañan a la imagen."""

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    city: str | None = None
    public_image_url: str | None = Field(
        default=None,
        description="URL pública de la imagen, necesaria para proveedores como Google Lens vía SerpApi.",
    )

    @property
    def has_clues(self) -> bool:
        return bool(self.name or self.email or self.phone or self.city)


@dataclass(slots=True)
class UploadedImage:
    data: bytes
    mime: str
    filename: str


@dataclass(slots=True)
class Candidate:
    """Hallazgo interno antes de comparar rostros y puntuar."""

    source: str
    platform: str
    title: str
    url: str
    snippet: str = ""
    image_url: str | None = None
    matched_clues: set[str] = field(default_factory=set)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ModuleOutcome:
    candidates: list[Candidate] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)


class MatchResult(BaseModel):
    """Resultado final emitido por SSE, ya puntuado y ordenable."""

    id: str
    source: str
    platform: str
    title: str
    url: str
    snippet: str | None = None
    image_url: str | None = None
    similarity: float = Field(0.0, ge=0, le=100, description="Similitud facial estimada (0-100).")
    confidence: float = Field(0.0, ge=0, le=100, description="Confianza combinada de pistas y rostro.")
    match_level: MatchLevel
    matched_clues: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    # Índice de certeza progresivo: sube al cruzar más pistas.
    certainty_level: str = Field("base", description="base | alta | maxima")
    certainty_label: str = Field("Confianza base")
    evidence_count: int = Field(0, ge=0, description="Pistas distintas que coinciden.")
    evidence: list[str] = Field(default_factory=list, description="Pistas cruzadas en este resultado.")


class ModuleStatusEvent(BaseModel):
    id: str
    label: str
    status: str
    count: int | None = None
    error: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
