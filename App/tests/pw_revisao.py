"""Ecrã de revisão (Playwright, API real em localhost, filtro e fila ligados). Uso (venv_app): python App/tests/pw_revisao.py"""
import io, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:8812/"
tmp = tempfile.mkdtemp(prefix="pv_rev_")
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.app:app", "--port", "8812", "--log-level", "warning"],
                       cwd=RAIZ, env={**os.environ, "APP_DADOS": tmp, "ADMIN_TOKEN": "tok-teste", "PV_REVISAO": "1", "PV_FILTRO_CARAS": "1"})
try:
    for _ in range(40):
        try:
            urllib.request.urlopen(URL + "api/saude", timeout=1); break
        except Exception:
            time.sleep(.5)
    b = io.BytesIO(); Image.new("RGB", (900, 600), (110, 150, 120)).save(b, "JPEG")
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge")
        pg = nav.new_context(user_agent="pw-rev", viewport={"width": 375, "height": 812}).new_page()
        erros = []; pg.on("pageerror", lambda e: erros.append(str(e)))
        r = pg.request.post(URL + "api/contributos", multipart={"lat": "41.1488", "lng": "-8.6064", "pol": "p", "tipo": "estreito",
                            "texto": "Buraco fundo no passeio", "foto": {"name": "f.jpg", "mimeType": "image/jpeg", "buffer": b.getvalue()}})
        assert r.status == 201, r.status
        assert pg.request.get(URL + "api/contributos").json() == []  # na fila: invisível
        pg.goto(URL + "revisao.html")
        pg.fill("#t", "errado"); pg.click("form button"); pg.wait_for_timeout(500)
        assert "inválido" in pg.inner_text("#aviso")
        pg.fill("#t", "tok-teste"); pg.click("form button"); pg.wait_for_selector(".item img")
        pg.wait_for_function("document.querySelector('.item img').naturalWidth>0")
        pg.screenshot(path=str(Path(tmp) / "revisao.png"))
        pg.click("button.ok >> text=Aprovar"); pg.wait_for_timeout(500)
        assert len(pg.request.get(URL + "api/contributos").json()) == 1
        assert not erros, erros
        nav.close()
    print("revisao ok", tmp)
finally:
    srv.terminate()
