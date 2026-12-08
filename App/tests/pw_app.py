"""Teste de ponta a ponta (Playwright + API real em localhost, dados temporários), a 375 e 1440 px.
Uso (venv_app): python App/tests/pw_app.py   (precisa de Edge instalado)"""
import io, os, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
PORTA = 8811
URL = f"http://127.0.0.1:{PORTA}/"
tmp = tempfile.mkdtemp(prefix="pv_app_")
foto = Path(tmp) / "rua.jpg"
Image.new("RGB", (1600, 1200), (110, 150, 120)).save(foto, "JPEG")
srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.app:app", "--port", str(PORTA), "--log-level", "warning"],
                       cwd=RAIZ, env={**os.environ, "APP_DADOS": tmp})
try:
    for _ in range(40):
        try:
            urllib.request.urlopen(URL + "api/saude", timeout=1); break
        except Exception:
            time.sleep(.5)
    erros = []
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        for nome, w, h in (("m", 375, 812), ("d", 1440, 900)):
            ctx = b.new_context(viewport={"width": w, "height": h}, geolocation={"latitude": 41.1579, "longitude": -8.6291}, permissions=["geolocation"])
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.goto(URL); pg.wait_for_timeout(800)
            assert "CONTRIBUTOS NO MAPA" in pg.inner_text("body"), "entrada sem contagem"
            pg.get_by_text("Sugerir agora").click()
            pg.set_input_files("#gal", str(foto)); pg.wait_for_selector("#lf"); pg.wait_for_timeout(800)
            assert "GPS" in pg.inner_text("#gps"), "GPS não aplicado"
            pg.get_by_text("Confirmar local").click()
            pg.fill("textarea", "Passeio estreito junto à paragem, não passa uma cadeira de rodas")
            pg.get_by_text("Continuar").click()
            pg.get_by_text("Enviar para o mapa").click()
            pg.wait_for_selector("text=Contributo enviado", timeout=15000)
            assert "Guarde este código" in pg.inner_text("body")
            pg.get_by_text("Ver no mapa").click(); pg.wait_for_timeout(1200)
            assert "Passeio estreito" in pg.inner_text("body") or "PROBLEMA" in pg.inner_text("body")
            n = pg.evaluate("CONTR.length"); assert n >= 1
            img_ok = pg.evaluate("[...document.images].some(i=>i.src.includes('/fotos/')&&i.naturalWidth>0)")
            assert img_ok, "foto desfocada não carregou"
            pg.screenshot(path=str(Path(tmp) / f"{nome}_ficha.png"))
            # denunciar → desaparece do mapa
            if w < 900:
                pg.locator(".faixa").click(); pg.wait_for_timeout(300)
            pg.get_by_text("Retirar ou denunciar").first.click()
            pg.get_by_text("Enviar denúncia").click(); pg.wait_for_selector("text=Denúncia registada")
            assert pg.evaluate("fetch('/api/contributos').then(r=>r.json()).then(j=>j.length)") == 0
            ctx.close()
            print(nome, "ok")
        b.close()
    print("erros JS:", erros)
    assert not erros
    print("capturas em", tmp)
finally:
    srv.terminate()
