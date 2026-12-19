from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit

from .models import MatchLevel, MatchResult

LEVEL_RANK: dict[str, int] = {
    MatchLevel.low.value: 1,
    MatchLevel.medium.value: 2,
    MatchLevel.high.value: 3,
    MatchLevel.very_high.value: 4,
}

CLUE_WEIGHTS: dict[str, int] = {
    "rostro": 30,
    "imagen": 18,
    "nombre": 22,
    "correo": 22,
    "alias": 10,
    "telefono": 18,
    "ciudad": 8,
    "web": 8,
    "registro": 12,
}

_TRACKING_PARAMS = {"gclid", "fbclid", "yclid", "mc_cid", "mc_eid", "ref_src"}


def cosine_to_percent(cosine: float | None) -> float | None:
    """Convierte similitud coseno de embeddings faciales a porcentaje 0-100.

    La escala se calibra para caras de InsightFace: valores cercanos a 0.1 se
    consideran 0 % y a partir de 0.8 se saturan en 100 %.
    """

    if cosine is None:
        return None
    normalized = max(0.0, min(1.0, (float(cosine) - 0.1) / 0.7))
    return round(normalized * 100, 1)


def clue_confidence(clues: set[str] | list[str]) -> float:
    unique = set(clues)
    if not unique:
        return 0.0
    score = 30 + sum(CLUE_WEIGHTS.get(clue, 4) for clue in unique)
    return float(min(100, score))


def combined_confidence(similarity: float | None, clues: set[str] | list[str]) -> float:
    clue_score = clue_confidence(clues)
    if similarity is None:
        return clue_score
    if clue_score == 0:
        return round(float(similarity), 1)
    return round(min(100.0, 0.8 * float(similarity) + 0.2 * clue_score), 1)


def level_for(confidence: float) -> MatchLevel:
    if confidence >= 85:
        return MatchLevel.very_high
    if confidence >= 70:
        return MatchLevel.high
    if confidence >= 50:
        return MatchLevel.medium
    return MatchLevel.low


def canonical_url(url: str) -> str:
    """Normaliza URLs para deduplicar hallazgos entre módulos."""

    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return url.strip().lower()

    if not parts.netloc:
        return url.strip().lower()

    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in _TRACKING_PARAMS
    ]
    netloc = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"
    return f"{netloc}{path}" + (f"?{urlencode(sorted(query))}" if query else "")


def rank_key(result: MatchResult) -> tuple[float, int, int, float]:
    return (
        float(result.similarity),
        LEVEL_RANK.get(result.match_level.value, 0),
        len(result.matched_clues),
        float(result.confidence),
    )


def dedupe_and_rank(results: list[MatchResult], min_confidence: float = 30.0) -> list[MatchResult]:
    """Fusiona duplicados por URL y ordena por similitud y nivel de coincidencia."""

    merged: dict[str, MatchResult] = {}

    for result in results:
        if result.confidence < min_confidence and result.similarity < min_confidence:
            continue

        key = canonical_url(result.url)
        existing = merged.get(key)
        if existing is None:
            merged[key] = result
            continue

        clues = sorted(set(existing.matched_clues) | set(result.matched_clues))
        similarity = max(existing.similarity, result.similarity)
        confidence = combined_confidence(similarity if similarity > 0 else None, clues)
        best = existing if rank_key(existing) >= rank_key(result) else result
        merged[key] = best.model_copy(update={
            "similarity": similarity,
            "confidence": confidence,
            "match_level": level_for(confidence),
            "matched_clues": clues,
        })

    return sorted(merged.values(), key=rank_key, reverse=True)
