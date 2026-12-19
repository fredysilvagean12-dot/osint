from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from ..config import Settings
from ..face import FaceEngine
from ..models import Candidate, ModuleOutcome, SearchQuery
from ..ranking import canonical_url
from ..websearch import WebSearchService


@dataclass(slots=True)
class SearchContext:
    image: bytes
    image_mime: str
    query: SearchQuery
    settings: Settings
    http: httpx.AsyncClient
    face: FaceEngine
    web: WebSearchService


class BaseModule(ABC):
    id: str
    label: str

    @abstractmethod
    async def run(self, context: SearchContext) -> ModuleOutcome:
        raise NotImplementedError


def host_label(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower().removeprefix("www.")
    except ValueError:
        return "Web"
    return host or "Web"


def dedupe_candidates(candidates: list[Candidate]) -> list[Candidate]:
    merged: dict[str, Candidate] = {}
    for candidate in candidates:
        key = canonical_url(candidate.url)
        existing = merged.get(key)
        if existing is None:
            merged[key] = candidate
            continue
        existing.matched_clues |= candidate.matched_clues
        if not existing.image_url and candidate.image_url:
            existing.image_url = candidate.image_url
        if not existing.snippet and candidate.snippet:
            existing.snippet = candidate.snippet
    return list(merged.values())
