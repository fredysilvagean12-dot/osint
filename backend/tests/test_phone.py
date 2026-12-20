from __future__ import annotations

from app.modules.phone_lookup import analyze_phone


def test_analyze_phone_valido():
    data = analyze_phone("+51999999999", "PE")
    assert data["valid"] is True
    assert data["e164"] == "+51999999999"
    assert data["line_type"]
    assert "carrier" in data


def test_analyze_phone_vacio_o_invalido():
    assert analyze_phone("")["valid"] is False
    assert analyze_phone("abc", "PE")["valid"] is False
