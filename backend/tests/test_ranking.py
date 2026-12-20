from __future__ import annotations

from app.models import MatchLevel, MatchResult
from app.ranking import (
    certainty_for,
    clue_confidence,
    combined_confidence,
    cosine_to_percent,
    dedupe_and_rank,
    level_for,
    progressive_confidence,
)


def make_result(**overrides) -> MatchResult:
    values = {
        "id": "abc123",
        "source": "web",
        "platform": "Ejemplo",
        "title": "Perfil de ejemplo",
        "url": "https://example.com/perfil",
        "similarity": 0.0,
        "confidence": 0.0,
        "match_level": MatchLevel.low,
        "matched_clues": [],
    }
    values.update(overrides)
    return MatchResult(**values)


def test_cosine_to_percent_is_bounded_and_monotonic():
    assert cosine_to_percent(None) is None
    assert cosine_to_percent(0.0) == 0.0
    assert cosine_to_percent(0.1) == 0.0
    assert cosine_to_percent(0.8) == 100.0
    assert cosine_to_percent(1.5) == 100.0
    assert cosine_to_percent(0.45) == 50.0
    assert cosine_to_percent(0.3) < cosine_to_percent(0.6)


def test_clue_confidence_and_levels():
    assert clue_confidence([]) == 0.0
    assert clue_confidence({"nombre"}) == 52.0
    assert clue_confidence({"rostro", "nombre"}) == 82.0
    assert level_for(90) is MatchLevel.very_high
    assert level_for(75) is MatchLevel.high
    assert level_for(55) is MatchLevel.medium
    assert level_for(20) is MatchLevel.low


def test_combined_confidence_prioriza_rostro_con_pocas_pistas():
    confidence = combined_confidence(96.0, {"nombre"})
    assert confidence == 87.2
    assert level_for(confidence) is MatchLevel.very_high
    assert combined_confidence(None, {"correo", "alias"}) == 62.0


def test_dedupe_merges_clues_and_prioriza_certeza():
    first = make_result(
        id="a",
        url="https://example.com/perfil?utm_source=x",
        similarity=70.0,
        confidence=76.0,
        match_level=MatchLevel.high,
        matched_clues=["nombre"],
    )
    second = make_result(
        id="b",
        url="https://www.example.com/perfil/",
        similarity=0.0,
        confidence=52.0,
        match_level=MatchLevel.medium,
        matched_clues=["correo"],
    )
    third = make_result(
        id="c",
        url="https://otro.example.org/ana",
        similarity=91.0,
        confidence=91.0,
        match_level=MatchLevel.very_high,
        matched_clues=["rostro"],
    )

    ranked = dedupe_and_rank([first, second, third])

    # "a" cruza nombre + correo (2 pistas) y supera a "c", que solo tiene rostro.
    assert [item.id for item in ranked] == ["a", "c"]
    merged = ranked[0]
    assert merged.similarity == 70.0
    assert set(merged.matched_clues) == {"nombre", "correo"}
    # Similaridad 70 también cuenta como evidencia de rostro: 3 familias.
    assert merged.certainty_level == "maxima"
    assert merged.evidence_count == 3
    assert merged.confidence == 94.8


def test_certainty_index_sube_con_cada_pista_cruzada():
    assert certainty_for({"nombre"}) == ("base", 1)
    assert certainty_for({"rostro", "nombre"}) == ("alta", 2)
    assert certainty_for({"rostro", "nombre", "correo"}) == ("maxima", 3)
    assert certainty_for({"rostro", "nombre", "correo", "telefono"}) == ("maxima", 4)
    # La similitud facial alta también cuenta como pista de rostro.
    assert certainty_for(set(), similarity=90.0) == ("base", 1)


def test_progressive_confidence_bonifica_cruces_y_penaliza_homonimos():
    base, level_base, _ = progressive_confidence(90.0, {"rostro"})
    two, level_two, _ = progressive_confidence(90.0, {"rostro", "nombre"})
    three, level_three, _ = progressive_confidence(90.0, {"rostro", "nombre", "correo"})

    assert level_base == "base"
    assert level_two == "alta"
    assert level_three == "maxima"
    assert base < two <= three <= 100

    homonym, _, _ = progressive_confidence(10.0, {"nombre"}, face_compared=True)
    plain, _, _ = progressive_confidence(10.0, {"nombre"})
    assert homonym < plain


def test_dedupe_filters_low_confidence():
    low = make_result(confidence=10.0, similarity=0.0)
    assert dedupe_and_rank([low], min_confidence=30.0) == []
