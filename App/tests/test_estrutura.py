"""Verificações sem dependências (correm com qualquer Python): ficheiros da App e polígono do Porto."""
import json
from pathlib import Path

APP = Path(__file__).resolve().parents[1]


def test_ficheiros_da_pwa():
    for f in ("web/index.html", "web/sw.js", "web/manifest.json", "api/app.py", "api/porto.geojson", "requirements.txt"):
        assert (APP / f).exists(), f


def test_poligono_do_porto():
    g = json.loads((APP / "api/porto.geojson").read_text(encoding="utf-8"))
    assert g["type"] == "Polygon" and len(g["coordinates"][0]) > 100
    lng = [p[0] for p in g["coordinates"][0]]; lat = [p[1] for p in g["coordinates"][0]]
    assert -8.70 < min(lng) and max(lng) < -8.54 and 41.13 < min(lat) and max(lat) < 41.19


def test_pwa_sem_chave_nem_caminho_pessoal():
    html = (APP / "web/index.html").read_text(encoding="utf-8")
    assert "C:\\Users" not in html and "AZURE" not in html and "OPENROUTER" not in html


def test_mosaicos_com_chave_carto():
    import re
    html = (APP / "web/index.html").read_text(encoding="utf-8")
    html = re.sub(r'<meta http-equiv="Content-Security-Policy"[^>]*>', "", html)  # a política CSP nomeia o domínio, não é um mosaico
    assert html.count("basemaps.cartocdn.com") == html.count("png?key=")


def test_amp_da_pwa_igual_ao_da_api():
    import re
    html = (APP / "web/index.html").read_text(encoding="utf-8")
    m = re.search(r"/\*AMP\*/const AMP=(.*?);/\*FIM_AMP\*/", html, re.S)
    assert m and json.loads(m.group(1)) == json.loads((APP / "api/amp.json").read_text(encoding="utf-8"))
