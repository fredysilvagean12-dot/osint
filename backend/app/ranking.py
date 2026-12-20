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

# Índice de certeza progresivo: 1 pista = base, 2 = alta, 3+ = máxima.
CERTAINTY_BASE = "base"
CERTAINTY_HIGH = "alta"
CERTAINTY_MAX = "maxima"

CERTAINTY_LABELS: dict[str, str] = {
    CERTAINTY_BASE: "Confianza base",
    CERTAINTY_HIGH: "Alta certeza",
    CERTAINTY_MAX: "Máxima certeza · Identidad confirmada",
}

CERTAINTY_BONUS: dict[str, float] = {
    CERTAINTY_BASE: 0.0,
    CERTAINTY_HIGH: 14.0,
    CERTAINTY_MAX: 24.0,
}

CERTAINTY_RANK: dict[str, int] = {
    CERTAINTY_BASE: 1,
    CERTAINTY_HIGH: 2,
    CERTAINTY_MAX: 3,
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


def evidence_families(
    clues: set[str] | list[str],
    similarity: float | None = None,
    face_threshold: float = 45.0,
) -> set[str]:
    """Pistas distintas que coinciden, agrupadas por familia.

    ``rostro`` cuenta si el vector facial superó el umbral o si el candidato
    trae la marca ``rostro``/``imagen``; ``nombre`` agrupa nombre y alias.
    """

    unique = set(clues)
    families: set[str] = set()
    if "rostro" in unique or "imagen" in unique:
        families.add("rostro")
    elif similarity is not None and float(similarity) >= face_threshold:
        families.add("rostro")
    if unique & {"nombre", "alias"}:
        families.add("nombre")
    if "correo" in unique:
        families.add("correo")
    if "telefono" in unique:
        families.add("telefono")
    return families


def certainty_for(
    clues: set[str] | list[str],
    similarity: float | None = None,
    face_threshold: float = 45.0,
) -> tuple[str, int]:
    """Devuelve ``(nivel, número_de_pistas)`` del índice de certeza."""

    count = len(evidence_families(clues, similarity, face_threshold))
    if count >= 3:
        return CERTAINTY_MAX, count
    if count == 2:
        return CERTAINTY_HIGH, count
    return CERTAINTY_BASE, count


def progressive_confidence(
    similarity: float | None,
    clues: set[str] | list[str],
    *,
    face_compared: bool = False,
    face_threshold: float = 45.0,
) -> tuple[float, str, int]:
    """Confianza con bonificación fuerte por cruce de pistas.

    Si el candidato coincide por nombre pero su imagen tiene baja similitud
    facial, se penaliza para filtrar homónimos automáticamente.
    """

    unique = set(clues)
    confidence = combined_confidence(similarity, unique)
    level, count = certainty_for(unique, similarity, face_threshold)
    confidence = min(100.0, confidence + CERTAINTY_BONUS[level])

    homonym = (
        face_compared
        and similarity is not None
        and float(similarity) < face_threshold
        and bool(unique & {"nombre", "alias"})
    )
    if homonym:
        confidence *= 0.55

    return round(confidence, 1), level, count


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
        float(result.confidence),
        CERTAINTY_RANK.get(result.certainty_level, 1),
        LEVEL_RANK.get(result.match_level.value, 0),
        float(result.similarity),
    )


def dedupe_and_rank(
    results: list[MatchResult],
    min_confidence: float = 30.0,
    face_threshold: float = 45.0,
) -> list[MatchResult]:
    """Fusiona duplicados por URL, cruza pistas y ordena por certeza."""

    merged: dict[str, MatchResult] = {}

    for result in results:
        key = canonical_url(result.url)
        existing = merged.get(key)
        if existing is None:
            merged[key] = result
            continue

        clues = sorted(set(existing.matched_clues) | set(result.matched_clues))
        similarity = max(existing.similarity, result.similarity)
        best = existing if rank_key(existing) >= rank_key(result) else result
        metadata = {**existing.metadata, **result.metadata}
        metadata["face_compared"] = bool(
            existing.metadata.get("face_compared") or result.metadata.get("face_compared")
        )
        merged[key] = best.model_copy(update={
            "similarity": similarity,
            "matched_clues": clues,
            "metadata": metadata,
        })

    ranked: list[MatchResult] = []
    for result in merged.values():
        clues = sorted(set(result.matched_clues))
        similarity = result.similarity if result.similarity > 0 else None
        face_compared = bool(result.metadata.get("face_compared"))
        confidence, level, count = progressive_confidence(
            similarity,
            clues,
            face_compared=face_compared,
            face_threshold=face_threshold,
        )

        if confidence < min_confidence and (result.similarity or 0) < min_confidence:
            continue

        ranked.append(result.model_copy(update={
            "confidence": confidence,
            "match_level": level_for(confidence),
            "certainty_level": level,
            "certainty_label": CERTAINTY_LABELS[level],
            "evidence_count": count,
            "evidence": clues,
            "matched_clues": clues,
        }))

    return sorted(ranked, key=rank_key, reverse=True)
