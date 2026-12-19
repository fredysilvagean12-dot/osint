from __future__ import annotations

from app.modules.reverse_image import find_yandex_result_url, parse_serpapi_lens


def test_parse_serpapi_lens():
    payload = {
        "visual_matches": [
            {
                "title": "Ana en LinkedIn",
                "link": "https://www.linkedin.com/in/ana-demo",
                "source": "LinkedIn",
                "thumbnail": "https://img.example.com/ana.jpg",
                "snippet": "Analista",
            },
            {"title": "Sin enlace"},
        ]
    }
    candidates = parse_serpapi_lens(payload)
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.platform == "LinkedIn"
    assert candidate.matched_clues == {"imagen"}
    assert candidate.metadata["provider"] == "google_lens"


def test_find_yandex_result_url_anidada():
    payload = {
        "blocks": [
            {"params": {"other": "x"}},
            {"params": {"url": "/images/search?cbir_id=123"}},
        ]
    }
    assert find_yandex_result_url(payload) == "/images/search?cbir_id=123"
    assert find_yandex_result_url({"blocks": []}) is None
