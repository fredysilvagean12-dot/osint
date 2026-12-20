from __future__ import annotations

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import Settings, get_settings
from .face import FaceEngine
from .routes import router
from .search import build_modules
from .websearch import WebSearchService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.http = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.http_timeout),
            headers={"User-Agent": settings.user_agent},
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
            follow_redirects=False,
        )
        app.state.face_engine = FaceEngine(settings)
        app.state.web = WebSearchService(settings, app.state.http)
        app.state.modules = build_modules()
        try:
            yield
        finally:
            await app.state.http.aclose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description=(
            "API de búsqueda OSINT sobre fuentes públicas. Ejecuta cinco módulos en "
            "paralelo con asyncio y transmite los resultados ordenados por SSE. "
            "Los resultados son indicios, no verificaciones de identidad."
        ),
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        # Permite que una página HTTPS (GitHub Pages) llame al 127.0.0.1
        # local: Chrome exige esta cabecera en el preflight de red privada.
        allow_private_network=True,
    )
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    async def root() -> dict:
        return {
            "app": settings.app_name,
            "version": settings.version,
            "docs": "/docs",
            "stream": "POST /api/search/stream",
        }

    return app


app = create_app()
