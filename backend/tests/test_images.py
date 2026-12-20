from __future__ import annotations

from app.images import extract_og_image


def test_extract_og_image_prioriza_og():
    html = """
    <html><head>
      <meta property="og:image" content="https://cdn.example.com/ana.jpg">
      <meta name="twitter:image" content="https://cdn.example.com/otra.jpg">
    </head></html>
    """
    assert extract_og_image(html) == "https://cdn.example.com/ana.jpg"


def test_extract_og_image_twitter_y_vacio():
    assert extract_og_image('<meta name="twitter:image" content="/avatar.png">') == "/avatar.png"
    assert extract_og_image("<html><body>sin meta</body></html>") is None
