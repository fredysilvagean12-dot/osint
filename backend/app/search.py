from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator

import httpx

from .config import Settings
from .correlation import correlate_candidates
from .face import FaceEngine, FaceSignature
from .matching import FaceMatcher
from .models import Candidate
from .modules.base import BaseModule, SearchContext
from .modules.email_lookup import EmailLookupModule
from .modules.phone_lookup import PhoneLookupModule
from .modules.reverse_image import ReverseImageModule
from .modules.social import SocialNameModule
from .modules.web_lookup import WebDorkModule
from .ranking import (
    CERTAINTY_BASE,
    CERTAINTY_HIGH,
    CERTAINTY_LABELS,
    CERTAINTY_MAX,
    dedupe_and_rank,
    evidence_families,
)
from .websearch import WebSearchService

logger = logging.getLogger(__name__)


def build_modules() -> list[BaseModule]:
    return [
        ReverseImageModule(),
        SocialNameModule(),
        EmailLookupModule(),
        PhoneLookupModule(),
        WebDorkModule(),
    ]


def sse_event(event: str, payload: dict) -> str:
    data = json.dumps(payload, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {data}\n\n"


def module_applies(module: BaseModule, context: SearchContext) -> bool:
    """Cada módulo corre solo si el usuario aportó su pista."""

    query = context.query
    if module.id == "reverse_image":
        return bool(context.image)
    if module.id == "social":
        return bool(query.name or query.email)
    if module.id == "email":
        return bool(query.email)
    if module.id == "phone":
        return bool(query.phone)
    if module.id == "web":
        return bool(query.name or query.email or query.phone or query.city)
    return True


def certainty_ceiling(context: SearchContext) -> str:
    families = 0
    if context.image:
        families += 1
    if context.query.name:
        families += 1
    if context.query.email:
        families += 1
    if context.query.phone:
        families += 1
    if families >= 3:
        return CERTAINTY_MAX
    if families == 2:
        return CERTAINTY_HIGH
    return CERTAINTY_BASE


class SearchOrchestrator:
    """Ejecuta los módulos en paralelo y emite el resultado por SSE.

    Los módulos corren simultáneamente con `asyncio`; su estado se emite en vivo.
    Los resultados se envían al final, ya fusionados y ordenados por similitud
    facial y nivel de coincidencia, para garantizar un orden global correcto.
    """

    def __init__(
        self,
        settings: Settings,
        face_engine: FaceEngine,
        modules: list[BaseModule],
        http: httpx.AsyncClient,
    ) -> None:
        self.settings = settings
        self.face_engine = face_engine
        self.modules = modules
        self.http = http

    async def stream(self, context: SearchContext) -> AsyncIterator[str]:
        started = time.perf_counter()
        session_id = uuid.uuid4().hex[:12]

        active_modules = [module for module in self.modules if module_applies(module, context)]
        ceiling = certainty_ceiling(context)

        yield sse_event("session", {
            "id": session_id,
            "modules": [{"id": module.id, "label": module.label} for module in active_modules],
            "input": {
                "has_image": bool(context.image),
                "has_name": bool(context.query.name),
                "has_email": bool(context.query.email),
                "has_phone": bool(context.query.phone),
                "has_city": bool(context.query.city),
            },
        })

        # Plan progresivo: qué corre con cada pista y hasta dónde puede llegar
        # la certeza con lo ingresado.
        yield sse_event("plan", {
            "clues": [
                {"id": "foto", "label": "Foto + rostro", "active": bool(context.image), "engine": "buffalo_l"},
                {"id": "nombre", "label": "Nombre / alias", "active": bool(context.query.name)},
                {"id": "correo", "label": "Correo", "active": bool(context.query.email)},
                {"id": "telefono", "label": "Teléfono", "active": bool(context.query.phone)},
            ],
            "active_clues": [
                clue for clue, active in (
                    ("foto", bool(context.image)),
                    ("nombre", bool(context.query.name)),
                    ("correo", bool(context.query.email)),
                    ("telefono", bool(context.query.phone)),
                ) if active
            ],
            "max_certainty": ceiling,
            "max_certainty_label": CERTAINTY_LABELS[ceiling],
        })

        queue: asyncio.Queue[tuple[str, dict]] = asyncio.Queue()
        candidates: list[Candidate] = []
        module_meta: dict[str, dict] = {}

        async def worker(module: BaseModule) -> None:
            queue.put_nowait(("module", {
                "id": module.id,
                "label": module.label,
                "status": "running",
            }))
            try:
                outcome = await asyncio.wait_for(
                    module.run(context),
                    timeout=self.settings.module_timeout,
                )
            except asyncio.CancelledError:
                raise
            except asyncio.TimeoutError:
                queue.put_nowait(("module", {
                    "id": module.id,
                    "label": module.label,
                    "status": "error",
                    "error": "timeout",
                }))
            except Exception as exc:
                logger.exception("Módulo %s falló", module.id)
                queue.put_nowait(("module", {
                    "id": module.id,
                    "label": module.label,
                    "status": "error",
                    "error": type(exc).__name__,
                }))
            else:
                candidates.extend(outcome.candidates)
                module_meta[module.id] = outcome.meta
                queue.put_nowait(("module", {
                    "id": module.id,
                    "label": module.label,
                    "status": "done",
                    "count": len(outcome.candidates),
                    "meta": outcome.meta,
                }))
            finally:
                queue.put_nowait(("worker_done", {}))

        # asyncio.gather implícito: cada módulo es una tarea concurrente y los
        # módulos, a su vez, lanzan sus consultas con gather.
        tasks = [asyncio.create_task(worker(module)) for module in active_modules]
        face_task = asyncio.create_task(self.face_engine.extract(context.image))

        try:
            pending = len(tasks)
            while pending:
                try:
                    kind, payload = await asyncio.wait_for(queue.get(), timeout=10)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue

                if kind == "worker_done":
                    pending -= 1
                    continue
                yield sse_event(kind, payload)

            yield sse_event("phase", {
                "id": "correlating",
                "label": "Cruzando pistas entre fuentes",
                "status": "running",
            })
            correlate_candidates(candidates, context.query)
            yield sse_event("cross", {
                "candidates": len(candidates),
                "with_two_or_more_clues": sum(
                    1 for candidate in candidates
                    if len(evidence_families(candidate.matched_clues)) >= 2
                ),
                "clues": sorted({clue for candidate in candidates for clue in candidate.matched_clues}),
            })

            try:
                signature = await asyncio.wait_for(face_task, timeout=self.settings.face_timeout)
            except Exception:
                signature = FaceSignature(engine="unavailable")

            yield sse_event("face", {
                "engine": signature.engine,
                "detected": signature.detected,
                "comparable": signature.embedding is not None,
                "faces_detected": signature.faces_detected,
                "det_score": signature.det_score,
            })

            yield sse_event("phase", {
                "id": "matching",
                "label": "Comparando rostros y ordenando",
                "status": "running",
            })

            matcher = FaceMatcher(self.face_engine, self.http, self.settings)
            try:
                enriched = await matcher.enrich(signature, candidates)
            except Exception:
                logger.exception("Falló la comparación de rostros")
                enriched = []

            ranked = dedupe_and_rank(
                enriched,
                min_confidence=self.settings.min_confidence,
                face_threshold=self.settings.face_match_threshold,
            )
            for result in ranked:
                yield sse_event("result", result.model_dump(mode="json"))

            certainty_summary = {CERTAINTY_BASE: 0, CERTAINTY_HIGH: 0, CERTAINTY_MAX: 0}
            for result in ranked:
                certainty_summary[result.certainty_level] = certainty_summary.get(result.certainty_level, 0) + 1

            yield sse_event("complete", {
                "id": session_id,
                "total": len(ranked),
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "sorted_by": ["certainty", "confidence", "similarity"],
                "certainty": certainty_summary,
                "max_certainty": ceiling,
                "modules_completed": sorted(module_meta),
            })
        finally:
            for task in tasks:
                task.cancel()
            face_task.cancel()
            await asyncio.gather(*tasks, face_task, return_exceptions=True)


async def collect_events(orchestrator: SearchOrchestrator, context: SearchContext) -> list[str]:
    """Utilidad para pruebas: consume el stream en una lista."""

    return [event async for event in orchestrator.stream(context)]
