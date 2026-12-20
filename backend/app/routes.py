from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse

from .config import Settings
from .images import sniff_image_mime
from .models import SearchQuery
from .modules.base import SearchContext
from .search import SearchOrchestrator
from .uploader import IMAGE_HOSTS

router = APIRouter(prefix="/api", tags=["búsqueda"])


@router.get("/health", summary="Estado del servicio")
async def health(request: Request) -> dict:
    settings: Settings = request.app.state.settings
    face_engine = getattr(request.app.state, "face_engine", None)
    modules = getattr(request.app.state, "modules", [])
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.version,
        "offline": settings.offline,
        "face_engine": face_engine.status if face_engine else "unavailable",
        "modules": [module.id for module in modules],
        "providers": {
            "serpapi_google_lens": bool(settings.serpapi_key),
            "image_upload": True,
            "image_hosts": list(IMAGE_HOSTS),
            "serper": bool(settings.serper_api_key),
            "github": bool(settings.github_token),
        },
        "certainty": {
            "levels": ["base", "alta", "maxima"],
            "face_threshold": settings.face_match_threshold,
        },
    }


@router.post(
    "/search/stream",
    summary="Buscar y transmitir resultados por SSE",
    response_class=StreamingResponse,
)
async def search_stream(
    request: Request,
    image: Annotated[UploadFile, File(description="Foto de referencia (JPG, PNG, WEBP, GIF o BMP)")],
    name: Annotated[str | None, Form(max_length=120)] = None,
    email: Annotated[str | None, Form(max_length=254)] = None,
    phone: Annotated[str | None, Form(max_length=32)] = None,
    city: Annotated[str | None, Form(max_length=80)] = None,
    public_image_url: Annotated[str | None, Form(max_length=2048)] = None,
) -> StreamingResponse:
    settings: Settings = request.app.state.settings

    data = await image.read(settings.max_image_bytes + 1)
    await image.close()

    if not data:
        raise HTTPException(status_code=400, detail="La imagen está vacía.")
    if len(data) > settings.max_image_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"La imagen supera el límite de {settings.max_image_bytes // (1024 * 1024)} MB.",
        )

    mime = sniff_image_mime(data)
    if mime is None:
        raise HTTPException(
            status_code=415,
            detail="Formato no soportado. Usa JPG, PNG, WEBP, GIF o BMP.",
        )

    query = SearchQuery(
        name=(name or "").strip() or None,
        email=(email or "").strip() or None,
        phone=(phone or "").strip() or None,
        city=(city or "").strip() or None,
        public_image_url=(public_image_url or "").strip() or None,
    )

    context = SearchContext(
        image=data,
        image_mime=mime,
        query=query,
        settings=settings,
        http=request.app.state.http,
        face=request.app.state.face_engine,
        web=request.app.state.web,
    )
    orchestrator = SearchOrchestrator(
        settings=settings,
        face_engine=request.app.state.face_engine,
        modules=request.app.state.modules,
        http=request.app.state.http,
    )

    return StreamingResponse(
        orchestrator.stream(context),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
