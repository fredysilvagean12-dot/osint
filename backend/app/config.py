from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


def _env_str(name: str) -> str | None:
    value = os.getenv(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_tuple(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if not raw:
        return default
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values or default


@dataclass(frozen=True, slots=True)
class Settings:
    """Configuración del backend, leída de variables RASTRO_*."""

    app_name: str = "Rastro OSINT API"
    version: str = "1.0.0"

    # Modo sin red (pruebas o despliegues aislados).
    offline: bool = False

    # Límites de entrada y de red.
    max_image_bytes: int = 10 * 1024 * 1024
    max_remote_image_bytes: int = 4 * 1024 * 1024
    http_timeout: float = 12.0
    module_timeout: float = 35.0
    face_timeout: float = 60.0
    web_concurrency: int = 3
    face_concurrency: int = 4

    # Umbrales de ranking.
    min_confidence: float = 30.0
    face_match_threshold: float = 45.0

    # CORS para el frontend local y GitHub Pages.
    cors_origins: tuple[str, ...] = (
        "*",
        "https://fredysilvagean12-dot.github.io",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://127.0.0.1:8000",
    )
    user_agent: str = "RastroOSINT/1.0 (public-data research; contact: local)"

    # Proveedores opcionales.
    serpapi_key: str | None = None
    google_lens_endpoint: str = "https://serpapi.com/search.json"
    # Alojamiento temporal de la imagen para obtener una URL pública que
    # Google Lens (SerpApi) pueda analizar. catbox.moe es el principal y
    # 0x0.st el respaldo; ninguno requiere clave.
    catbox_upload_endpoint: str = "https://catbox.moe/user/api.php"
    tmpfiles_upload_endpoint: str = "https://tmpfiles.org/api/v1/upload"
    pomf_upload_endpoint: str = "https://pomf.lain.la/upload.php"
    quax_upload_endpoint: str = "https://qu.ax/upload.php"
    zeroxzero_upload_endpoint: str = "https://0x0.st"
    serper_api_key: str | None = None
    github_token: str | None = None
    # Capa SearXNG adicional. Muchas instancias públicas deshabilitan el
    # formato JSON: se rota a la siguiente URL si una falla, da 429 o 403.
    searxng_urls: tuple[str, ...] = (
        "https://searxng.world",
        "https://suche.rzgierskopp.de",
        "https://searx.be",
        "https://search.inetol.net",
    )
    enable_searxng: bool = False
    # Token del proxy Bearer que protege la instancia SearXNG privada.
    searxng_bearer_token: str | None = None
    yandex_images_api_url: str | None = None
    yandex_api_key: str | None = None
    enable_yandex_upload: bool = False
    public_records_endpoint: str | None = None
    public_records_api_key: str | None = None

    # Búsqueda de teléfono.
    default_phone_region: str = "PE"

    # Motor facial.
    insightface_model: str = "buffalo_l"
    insightface_det_size: int = 640
    enable_face_engine: bool = True

    # Límites por módulo.
    web_results_per_query: int = 3

    @classmethod
    def from_env(cls) -> "Settings":
        defaults = cls()
        return cls(
            app_name=_env_str("RASTRO_APP_NAME") or defaults.app_name,
            version=_env_str("RASTRO_VERSION") or defaults.version,
            offline=_env_bool("RASTRO_OFFLINE", defaults.offline),
            max_image_bytes=_env_int("RASTRO_MAX_IMAGE_BYTES", defaults.max_image_bytes),
            max_remote_image_bytes=_env_int("RASTRO_MAX_REMOTE_IMAGE_BYTES", defaults.max_remote_image_bytes),
            http_timeout=_env_float("RASTRO_HTTP_TIMEOUT", defaults.http_timeout),
            module_timeout=_env_float("RASTRO_MODULE_TIMEOUT", defaults.module_timeout),
            face_timeout=_env_float("RASTRO_FACE_TIMEOUT", defaults.face_timeout),
            web_concurrency=_env_int("RASTRO_WEB_CONCURRENCY", defaults.web_concurrency),
            face_concurrency=_env_int("RASTRO_FACE_CONCURRENCY", defaults.face_concurrency),
            min_confidence=_env_float("RASTRO_MIN_CONFIDENCE", defaults.min_confidence),
            face_match_threshold=_env_float("RASTRO_FACE_MATCH_THRESHOLD", defaults.face_match_threshold),
            cors_origins=_env_tuple("RASTRO_CORS_ORIGINS", defaults.cors_origins),
            user_agent=_env_str("RASTRO_USER_AGENT") or defaults.user_agent,
            serpapi_key=_env_str("RASTRO_SERPAPI_KEY"),
            google_lens_endpoint=_env_str("RASTRO_GOOGLE_LENS_ENDPOINT") or defaults.google_lens_endpoint,
            catbox_upload_endpoint=_env_str("RASTRO_CATBOX_UPLOAD_ENDPOINT") or defaults.catbox_upload_endpoint,
            tmpfiles_upload_endpoint=_env_str("RASTRO_TMPFILES_UPLOAD_ENDPOINT") or defaults.tmpfiles_upload_endpoint,
            pomf_upload_endpoint=_env_str("RASTRO_POMF_UPLOAD_ENDPOINT") or defaults.pomf_upload_endpoint,
            quax_upload_endpoint=_env_str("RASTRO_QUAX_UPLOAD_ENDPOINT") or defaults.quax_upload_endpoint,
            zeroxzero_upload_endpoint=_env_str("RASTRO_ZEROXZERO_UPLOAD_ENDPOINT") or defaults.zeroxzero_upload_endpoint,
            serper_api_key=_env_str("RASTRO_SERPER_API_KEY"),
            github_token=_env_str("RASTRO_GITHUB_TOKEN"),
            searxng_urls=_env_tuple("RASTRO_SEARXNG_URLS", defaults.searxng_urls),
            enable_searxng=_env_bool("RASTRO_ENABLE_SEARXNG", defaults.enable_searxng),
            searxng_bearer_token=_env_str("RASTRO_SEARXNG_BEARER_TOKEN"),
            yandex_images_api_url=_env_str("RASTRO_YANDEX_IMAGES_API_URL"),
            yandex_api_key=_env_str("RASTRO_YANDEX_API_KEY"),
            enable_yandex_upload=_env_bool("RASTRO_ENABLE_YANDEX_UPLOAD", defaults.enable_yandex_upload),
            public_records_endpoint=_env_str("RASTRO_PUBLIC_RECORDS_ENDPOINT"),
            public_records_api_key=_env_str("RASTRO_PUBLIC_RECORDS_API_KEY"),
            default_phone_region=_env_str("RASTRO_DEFAULT_PHONE_REGION") or defaults.default_phone_region,
            insightface_model=_env_str("RASTRO_INSIGHTFACE_MODEL") or defaults.insightface_model,
            insightface_det_size=_env_int("RASTRO_INSIGHTFACE_DET_SIZE", defaults.insightface_det_size),
            enable_face_engine=_env_bool("RASTRO_ENABLE_FACE_ENGINE", defaults.enable_face_engine),
            web_results_per_query=_env_int("RASTRO_WEB_RESULTS_PER_QUERY", defaults.web_results_per_query),
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    return Settings.from_env()
