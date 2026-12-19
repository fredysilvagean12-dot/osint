from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator

import httpx

from .config import Settings
from .face import FaceEngine, FaceSignature
from .matching import FaceMatcher
from .models import Candidate
from .modules.base import BaseModule, SearchContext
from .modules.email_lookup import EmailLookupModule
from .modules.phone_lookup import PhoneLookupModule
from .modules.reverse_image import ReverseImageModule
from .modules.social import SocialNameModule
from .modules.web_lookup import WebDorkModule
from .ranking import dedupe_and_rank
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

        yield sse_event("session", {
            "id": session_id,
            "modules": [{"id": module.id, "label": module.label} for module in self.modules],
            "input": {
                "has_image": True,
                "has_name": bool(context.query.name),
                "has_email": bool(context.query.email),
                "has_phone": bool(context.query.phone),
            },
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

        tasks = [asyncio.create_task(worker(module)) for module in self.modules]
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

            ranked = dedupe_and_rank(enriched, min_confidence=self.settings.min_confidence)
            for result in ranked:
                yield sse_event("result", result.model_dump(mode="json"))

            yield sse_event("complete", {
                "id": session_id,
                "total": len(ranked),
                "elapsed_ms": int((time.perf_counter() - started) * 1000),
                "sorted_by": ["similarity", "match_level"],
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
