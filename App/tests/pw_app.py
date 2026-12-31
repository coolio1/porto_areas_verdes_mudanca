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
            assert pg.evaluate("[...document.querySelectorAll('#cort img')].filter(i=>i.naturalWidth>0).length") == 2, "cortina antes/depois não carregou"
            pg.set_input_files("#gal", str(foto)); pg.wait_for_selector("#lf"); pg.wait_for_timeout(800)
            assert "não tem localização" in pg.inner_text("#gps"), "galeria sem EXIF deve pedir o local"  # a galeria já não usa o GPS do telemóvel
            pg.locator("#lf").click(position={"x": 150, "y": 100}); pg.wait_for_timeout(400)
            pg.get_by_text("Confirmar local").click()
            pg.wait_for_selector("#des")
            assert pg.locator(".avisocmp a[href*='reportaporto.cm-porto.pt']").count() == 1  # aviso do ReportaPorto sempre visível
            assert pg.get_by_text("PROBLEMA OU IDEIA").count() == 0 and pg.locator("textarea").count() == 0  # fluxo fundido: uma só escolha
            assert "Guarde este código" not in pg.inner_text("body")
            assert pg.locator("#des > div > div").count() == 6, "faltam os seis desejos"
            pg.get_by_role("button", name="Mais sombra").click(); pg.get_by_role("button", name="Mais vida").click(); assert "2 de 4" in pg.inner_text("#barra")
            pg.get_by_role("button", name="Afinar").click(); pg.wait_for_selector("#afina")
            pg.get_by_role("button", name="Pérgola com sombra").click(); pg.get_by_role("button", name="Passeio estreito").click(); assert "3 de 4" in pg.inner_text("#barra"), "afinar não soma"
            pg.get_by_text("VER TODAS AS IDEIAS").click(); assert pg.locator("#lista button").count() >= 6, "catálogo não aparece"
            pg.fill("#pesq", "bicicleta"); assert pg.locator("#lista button").count() >= 2
            pg.fill("#pesq", "")
            pg.wait_for_timeout(500); assert pg.evaluate("[...document.querySelectorAll('.corpo img')].filter(i=>i.complete).every(i=>i.naturalWidth>0)"), "miniaturas sem imagem"
            pg.screenshot(path=str(Path(tmp) / f"{nome}_afinar.png"))
            pg.go_back(); pg.wait_for_selector("#des")
            pg.fill("#livre", "Passeio estreito junto à paragem, não passa uma cadeira de rodas")
            pg.get_by_text("Gerar e enviar").click()
            pg.wait_for_selector("text=GERADO POR IA", timeout=20000); pg.wait_for_timeout(500)
            assert pg.evaluate("[...document.images].some(i=>i.alt.startsWith('Redesenho')&&i.naturalWidth>0)"), "imagem do redesenho não carregou"
            assert pg.get_by_text("Partilhar antes e depois").count() == 1 and pg.locator("#cartao").count() == 1 and "Guarde este código" not in pg.inner_text("body")
            pg.get_by_role("button", name="Antes", exact=True).click(); assert pg.evaluate("document.querySelector('#cartao img').alt") == "A sua fotografia"
            pg.get_by_role("button", name="Depois", exact=True).click()
            pg.screenshot(path=str(Path(tmp) / f"{nome}_redesenho.png"))
            pg.get_by_text("Ver no mapa").click(); pg.wait_for_timeout(1200)
            assert "Passeio estreito" in pg.inner_text("body")  # o problema assinalado dá o tipo do contributo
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
