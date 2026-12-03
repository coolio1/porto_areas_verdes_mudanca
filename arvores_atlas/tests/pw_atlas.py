"""Teste de interacção do atlas (/arvores/) em file:// com Playwright (Edge, ou Chromium se não houver).
Corre:  python arvores_atlas/tests/pw_atlas.py   (precisa de `playwright`; gerar antes a página: python arvores_atlas/gerar_arvores.py)
Verifica: sem erros, sem rolagem horizontal, as vistas + fontes percorrem-se com «Seguinte», os filtros só abrem ao clicar,
espécie e idade mudam a contagem e o resumo do botão, o filtro esconde-se nos gráficos, o URL guarda a vista.
"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = (Path(__file__).resolve().parents[2] / "arvores" / "index.html").as_uri()
falhas = []


def ok(cond, msg):
    if not cond:
        falhas.append(msg)
        print("FALHA:", msg)


def lancar(p):
    try:
        return p.chromium.launch(channel="msedge")
    except Exception:
        return p.chromium.launch()


with sync_playwright() as p:
    b = lancar(p)
    for nome, vw, vh in (("largo", 1440, 900), ("telemovel", 375, 812)):
        pg = b.new_page(viewport={"width": vw, "height": vh})
        erros = []
        pg.on("pageerror", lambda e: erros.append(str(e)))
        pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
        pg.goto(URL)
        pg.wait_for_timeout(3000)
        total = pg.evaluate("window.__atlas.nVis()")
        ok(pg.locator(".fbar, .fb, .pop").count() == 0, f"{nome}: nao deve haver filtros sobre o mapa")
        ok(pg.evaluate("document.getElementById('filtros').hidden"), f"{nome}: a tira de filtros devia estar escondida sem filtros")
        # filtro de espécie (vista «Espécies», no painel)
        pg.evaluate("window.__atlas.ir(0, 1)"); pg.wait_for_timeout(200)
        pg.fill("#f-esp", "sobreiro"); pg.press("#f-esp", "Enter"); pg.wait_for_timeout(300)
        n_esp = pg.evaluate("window.__atlas.nVis()")
        ok(0 < n_esp < total, f"{nome}: a espécie devia reduzir a contagem ({n_esp} de {total})")
        ok(pg.inner_text("#ff-esp").startswith("Sobreiro"), f"{nome}: resumo da espécie ({pg.inner_text('#ff-esp')})")
        # filtro de idade (vista «Idades»; arrastar sobre as primeiras barras)
        pg.evaluate("window.__atlas.ir(0, 2)"); pg.wait_for_timeout(200)
        pg.locator("#i-barras").scroll_into_view_if_needed(); bx = pg.locator("#i-barras").bounding_box(); y = bx["y"] + bx["height"] / 2
        pg.mouse.move(bx["x"] + 5, y); pg.mouse.down(); pg.mouse.move(bx["x"] + bx["width"] * 0.25, y, steps=6); pg.mouse.up(); pg.wait_for_timeout(300)
        ok(pg.evaluate("window.__atlas.nVis()") < n_esp, f"{nome}: a idade devia reduzir a contagem")
        ok(pg.inner_text("#ff-ida").startswith("até"), f"{nome}: resumo da idade ({pg.inner_text('#ff-ida')})")
        ok(not pg.evaluate("document.getElementById('filtros').hidden"), f"{nome}: a tira de filtros devia aparecer")
        pg.click("#ff-ida"); pg.click("#ff-esp"); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.nVis()") == total, f"{nome}: limpar os filtros devia repor {total}")
        ok(pg.evaluate("document.getElementById('filtros').hidden"), f"{nome}: a tira devia esconder-se")
        # género escolhido dentro de uma só vista
        pg.evaluate("window.__atlas.ir(1, 1)"); pg.wait_for_timeout(200)
        pg.click('.gsel__b[data-g="Pinus"]'); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.estado().arg") == "Pinus", f"{nome}: o género devia mudar para Pinus")
        pg.evaluate("window.__atlas.ir(0, 0)"); pg.wait_for_timeout(100)
        # percurso por todas as vistas
        n, anterior = 0, None
        while True:
            h = pg.evaluate("location.hash")
            ok(h != anterior, f"{nome}: o URL não mudou na vista {n}")
            anterior = h
            ok(not pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{nome}: rolagem horizontal na vista {n}")
            n += 1
            if not pg.locator(".parte.on .vnav__s:not([hidden])").count():
                break
            pg.click(".parte.on .vnav__s"); pg.wait_for_timeout(120)
        ok(n == 28, f"{nome}: esperava 28 vistas (27 + fontes), vi {n}")
        ok(not erros, f"{nome}: erros na consola: {erros[:3]}")
        pg.close()
    b.close()

print("OK" if not falhas else f"{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
