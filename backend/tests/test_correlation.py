from __future__ import annotations

from app.correlation import correlate_candidates, detect_clues, profile_key
from app.models import Candidate, SearchQuery


def make_candidate(url: str, title: str, snippet: str = "") -> Candidate:
    return Candidate(source="test", platform="Web", title=title, url=url, snippet=snippet)


def test_profile_key_extrae_handle():
    assert profile_key("https://www.instagram.com/ana.perez/p/123") == ("instagram.com", "ana.perez")
    assert profile_key("https://linkedin.com/in/ana-perez") == ("linkedin.com", "ana-perez")
    assert profile_key("https://example.com/index.html") is None
    assert profile_key("https://example.com") is None


def test_detect_clues_encuentra_nombre_correo_y_telefono():
    query = SearchQuery(name="Ana Pérez", email="ana.perez@example.com", phone="+51999999999")
    candidate = make_candidate(
        "https://instagram.com/ana.perez",
        "Ana Pérez (@ana.perez)",
        "Contacto ana.perez@example.com · +51 999 999 999",
    )
    clues = detect_clues(candidate, query)
    assert {"nombre", "alias", "correo", "telefono"} <= clues


def test_correlate_propaga_pistas_del_mismo_perfil_y_handle():
    query = SearchQuery(name="Ana Pérez", email="ana.perez@example.com", phone="+51999999999")
    instagram = make_candidate(
        "https://instagram.com/ana.perez",
        "Ana Pérez (@ana.perez)",
        "Perfil público",
    )
    post = make_candidate(
        "https://instagram.com/ana.perez/p/123",
        "Publicación",
        "Escríbeme a ana.perez@example.com",
    )
    github = make_candidate(
        "https://github.com/anaperez",
        "@anaperez",
        "ana.perez@example.com",
    )
    facebook = make_candidate(
        "https://facebook.com/ana.perez",
        "Ana Pérez",
        "WhatsApp +51 999 999 999",
    )
    unrelated = make_candidate("https://example.com/otro", "Otra persona")

    correlated = correlate_candidates([instagram, post, github, facebook, unrelated], query)
    by_url = {candidate.url: candidate for candidate in correlated}

    assert {"nombre", "alias"} <= by_url["https://instagram.com/ana.perez"].matched_clues
    # El correo del post se propaga al perfil del mismo host + handle.
    assert "correo" in by_url["https://instagram.com/ana.perez"].matched_clues
    # El handle @anaperez une Instagram y GitHub por el alias del correo.
    assert {"nombre", "correo"} <= by_url["https://github.com/anaperez"].matched_clues
    # El teléfono de Facebook llega al mismo handle en Instagram.
    assert "telefono" in by_url["https://instagram.com/ana.perez"].matched_clues
    assert by_url["https://example.com/otro"].matched_clues == set()
