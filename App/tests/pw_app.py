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
                       cwd=RAIZ, env={**os.environ, "APP_DADOS": tmp, "PV_IA_FALSO": "1", "PV_REVISAO": "0", "PV_FILTRO_CARAS": "0"})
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
            ctx = b.new_context(user_agent=f"pw-teste-{nome}", viewport={"width": w, "height": h}, geolocation={"latitude": 41.1579, "longitude": -8.6291}, permissions=["geolocation"])
            pg = ctx.new_page()
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.goto(URL); pg.wait_for_timeout(800)
            assert "CONTRIBUTOS NO MAPA" in pg.inner_text("body"), "entrada sem contagem"
            assert pg.evaluate("[...document.querySelectorAll('#cort img')].filter(i=>i.naturalWidth>0).length") == 2, "cortina antes/depois não carregou"
            pg.get_by_role("button", name="Tirar fotografia").click()
            pg.set_input_files("#gal", str(foto)); pg.wait_for_selector("#lf"); pg.wait_for_timeout(800)
            assert "GPS" in pg.inner_text("#gps"), "GPS não aplicado"
            pg.get_by_text("Confirmar local").click()
            pg.fill("textarea", "Passeio estreito junto à paragem, não passa uma cadeira de rodas")
            pg.get_by_text("Continuar").click()
            assert pg.locator(".avisocmp a[href*='reportaporto.cm-porto.pt']").count() == 1  # aviso do ReportaPorto sempre visível
            assert pg.get_by_text("PROBLEMA OU IDEIA").count() == 0  # fluxo fundido: uma só pergunta
            pg.get_by_role("button", name="Árvores", exact=True).click()
            pg.get_by_text("Enviar para o mapa").click()
            pg.wait_for_selector("text=Contributo enviado", timeout=15000)
            assert "Guarde este código" in pg.inner_text("body")
            # redesenho (fornecedor simulado): oferta → escolher → gerar → antes/depois com rótulo de IA
            pg.get_by_text("Escolher e ver").click()
            assert pg.locator("#lista button").count() >= 6 and pg.locator("#pac button").count() == 3, "catálogo não aparece"
            pg.fill("#pesq", "bicicleta"); assert pg.locator("#lista button").count() >= 2 and "Ciclovia" in pg.inner_text("#lista") or "bicicleta" in pg.inner_text("#lista").lower()
            pg.fill("#pesq", "")
            pg.locator("#lista button[aria-label^='Ver exemplo']").first.click(); pg.wait_for_selector("#exov img")
            assert pg.evaluate("[...document.querySelectorAll('#exov img')].every(i=>i.complete&&i.naturalWidth>0)"), "exemplo sem imagens"
            pg.screenshot(path=str(Path(tmp) / f"{nome}_exemplo.png"))
            pg.get_by_role("button", name="Fechar").click(); assert pg.locator("#exov").count() == 0
            assert pg.evaluate("[...document.querySelectorAll('#lista img')].every(i=>i.complete&&i.naturalWidth>0)"), "miniaturas sem imagem"
            pg.get_by_role("button", name="Rua fresca").click(); assert "2 de 2" in pg.inner_text("#barra")
            pg.get_by_text("Gerar a imagem").click()
            pg.wait_for_selector("text=GERADO POR IA", timeout=20000); pg.wait_for_timeout(500)
            assert pg.evaluate("[...document.images].some(i=>i.alt.startsWith('Redesenho')&&i.naturalWidth>0)"), "imagem do redesenho não carregou"
            assert pg.get_by_text("Partilhar antes e depois").count() == 1 and pg.locator("#cartao").count() == 1
            pg.screenshot(path=str(Path(tmp) / f"{nome}_redesenho.png"))
            pg.get_by_text("Ver no mapa").click(); pg.wait_for_timeout(1200)
            assert "IDEIA" in pg.inner_text("body") or "Árvores" in pg.inner_text("body")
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
        # sem GPS e sem tocar no mapa: "Confirmar local" não avança (o pino por defeito não conta)
        ctx = b.new_context(user_agent="pw-teste-semgps", viewport={"width": 375, "height": 812})
        pg = ctx.new_page(); pg.goto(URL); pg.wait_for_timeout(800)
        pg.get_by_role("button", name="Tirar fotografia").click()
        pg.set_input_files("#gal", str(foto)); pg.wait_for_selector("#lf"); pg.wait_for_timeout(800)
        pg.get_by_text("Confirmar local").click(); pg.wait_for_timeout(300)
        assert "Falta o local" in pg.inner_text("#gps") and pg.locator("textarea").count() == 0, "avançou sem local"
        ctx.close(); print("sem GPS ok")
        # GPS lido do EXIF da foto da galeria (no aparelho), sem geolocalização do browser
        from PIL import Image as _I
        ex = _I.Exif(); ex[0x8825] = {1: "N", 2: (41.0, 8.0, 59.04), 3: "W", 4: (8.0, 37.0, 33.0)}
        eg = Path(tmp) / "gps.jpg"; _I.new("RGB", (200, 150), (90, 120, 100)).save(eg, exif=ex)
        ctx = b.new_context(user_agent="pw-teste-exif", viewport={"width": 375, "height": 812})
        pg = ctx.new_page(); pg.on("pageerror", lambda e: erros.append(str(e))); pg.goto(URL); pg.wait_for_timeout(800)
        pg.get_by_role("button", name="Tirar fotografia").click()
        pg.set_input_files("#gal", str(eg)); pg.wait_for_selector("#lf"); pg.wait_for_timeout(1000)
        la, lo = pg.evaluate("S.loc")
        assert abs(la - 41.1497) < 0.001 and abs(lo + 8.6258) < 0.001, f"EXIF mal lido: {la},{lo}"
        # ficha da rua
        pg.evaluate("CONTR=[{id:1,t:'arvores',la:41.15,lo:-8.6,a:2,d:'Hoje',texto:'Mais sombra',rua:\"Rua D'Exemplo\",freg:'Bonfim',foto:'x.jpg',ia:null}];S.ruaSel=CONTR[0].rua;ir('rua')")
        txt = pg.inner_text("body"); assert "1 contributo" in txt and "Mais sombra" in txt and "Imprimir" in txt
        kit = pg.input_value("#kit"); assert "freguesia de Bonfim" in kit and "Mais sombra" in kit and "Rua D'Exemplo" in kit, kit
        ctx.close(); print("exif e rua ok")
        b.close()
    print("erros JS:", erros)
    assert not erros
    print("capturas em", tmp)
finally:
    srv.terminate()
