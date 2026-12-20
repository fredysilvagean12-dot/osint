from __future__ import annotations

import re
from urllib.parse import urlsplit

from .aliases import alias_variants, extract_email_aliases, normalize_alias
from .models import Candidate, SearchQuery

# Segmentos de URL que no son un handle de perfil.
_NON_HANDLE = {
    "p",
    "in",
    "u",
    "search",
    "watch",
    "hashtag",
    "explore",
    "reel",
    "video",
    "people",
    "pages",
    "company",
    "groups",
    "profile.php",
    "photo.php",
    "status",
    "permalink.php",
    "posts",
    "about",
}

def name_tokens(name: str | None) -> list[str]:
    if not name:
        return []
    return [token for token in (normalize_alias(word) for word in name.split()) if len(token) >= 3]


_FILE_SUFFIXES = (
    ".php", ".html", ".htm", ".jpg", ".jpeg", ".png", ".webp", ".gif",
    ".json", ".xml", ".pdf", ".txt",
)


def handle_key(handle: str) -> str:
    """Clave laxa de un handle: ``ana.perez`` == ``anaperez`` == ``ana-perez``."""

    return re.sub(r"[._-]", "", handle)


def profile_key(url: str) -> tuple[str, str] | None:
    """Devuelve ``(host, handle)`` de una URL de perfil, o ``None``."""

    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    host = parts.netloc.lower().removeprefix("www.").removeprefix("m.")
    if not host:
        return None
    for segment in (item for item in parts.path.split("/") if item):
        lowered = segment.lower()
        if lowered in _NON_HANDLE or lowered.endswith(_FILE_SUFFIXES) or lowered.isdigit():
            continue
        handle = normalize_alias(segment)
        if len(handle) >= 3:
            return host, handle
    return None


def detect_clues(candidate: Candidate, query: SearchQuery) -> set[str]:
    """Busca cada pista del usuario en título, URL y snippet del candidato."""

    raw = f"{candidate.title} {candidate.url} {candidate.snippet}".lower()
    normalized = normalize_alias(raw)
    clues: set[str] = set()

    tokens = name_tokens(query.name)
    if tokens and (all(token in normalized for token in tokens) or (len(tokens) == 1 and tokens[0] in normalized)):
        clues.add("nombre")

    aliases = alias_variants(query.name, query.email)
    if aliases and any(alias in normalized for alias in aliases):
        clues.add("alias")

    if query.email and query.email.strip().lower() in raw:
        clues.add("correo")

    if query.phone:
        digits = re.sub(r"\D", "", query.phone)
        if len(digits) >= 7 and digits in re.sub(r"\D", "", raw):
            clues.add("telefono")

    if query.city and normalize_alias(query.city) in normalized:
        clues.add("ciudad")

    return clues


def correlate_candidates(candidates: list[Candidate], query: SearchQuery) -> list[Candidate]:
    """Cruza las pistas entre candidatos de la misma identidad.

    - Detecta nombre/alias/correo/teléfono dentro de cada hallazgo.
    - Propaga pistas entre resultados del mismo perfil (mismo host + handle).
    - Une handles que coinciden con el alias del correo o del nombre aunque
      provengan de plataformas distintas.
    """

    if not candidates:
        return []

    aliases = {normalize_alias(alias) for alias in alias_variants(query.name, query.email)}
    email_aliases = {normalize_alias(alias) for alias in extract_email_aliases(query.email or "")}
    known_handles = {handle_key(alias) for alias in aliases | email_aliases}

    profile_groups: dict[tuple[str, str], set[str]] = {}
    handle_groups: dict[str, set[str]] = {}

    for candidate in candidates:
        detected = detect_clues(candidate, query)
        candidate.matched_clues |= detected
        candidate.metadata["detected_clues"] = sorted(detected)

        key = profile_key(candidate.url)
        if key is None:
            continue
        profile_groups.setdefault(key, set()).update(candidate.matched_clues)
        collapsed = handle_key(key[1])
        if collapsed in known_handles:
            handle_groups.setdefault(collapsed, set()).update(candidate.matched_clues)

    for candidate in candidates:
        before = set(candidate.matched_clues)
        key = profile_key(candidate.url)
        if key is not None:
            candidate.matched_clues |= profile_groups.get(key, set())
            collapsed = handle_key(key[1])
            if collapsed in handle_groups:
                candidate.matched_clues |= handle_groups[collapsed]
        if candidate.matched_clues != before:
            candidate.metadata["correlated"] = True

    return candidates
