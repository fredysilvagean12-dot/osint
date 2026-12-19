from __future__ import annotations

from app.aliases import alias_variants, extract_email_aliases, normalize_alias


def test_normalize_alias_quita_acentos_y_simbolos():
    assert normalize_alias("  Ana María.Pérez+News ") == "anamaria.pereznews"


def test_extract_email_aliases_variantes():
    aliases = extract_email_aliases("Ana.Perez+news@example.com")
    assert "ana.perez" in aliases
    assert "anaperez" in aliases
    assert "ana_perez" in aliases
    assert "ana-perez" in aliases
    assert all("news" not in alias for alias in aliases)
    assert extract_email_aliases("no-es-correo") == []


def test_alias_variants_combina_nombre_y_correo():
    aliases = alias_variants("Ana María Pérez", "ana.perez@example.com")
    for expected in {"ana", "ana.perez", "anaperez", "ana.p", "aperez", "perez.ana"}:
        assert expected in aliases
    assert len(aliases) == len(set(aliases))
