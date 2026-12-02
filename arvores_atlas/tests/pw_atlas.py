"""Teste de interacção do atlas (/arvores/) em file:// com Playwright (Edge, ou Chromium se não houver).
Corre:  python arvores_atlas/tests/pw_atlas.py   (precisa de `playwright`; gerar antes a página: python arvores_atlas/gerar_arvores.py)
Verifica: sem erros, sem rolagem horizontal, as 32 vistas + fontes percorrem-se com «Seguinte», os filtros só abrem ao clicar,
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
        ok(pg.evaluate("getComputedStyle(document.getElementById('pop-esp')).display") == "none", f"{nome}: janela da espécie devia estar fechada")
        ok(pg.evaluate("getComputedStyle(document.getElementById('pop-ida')).display") == "none", f"{nome}: janela da idade devia estar fechada")
        # filtro de espécie
        pg.click("#fb-esp-b"); pg.fill("#f-esp", "sobreiro"); pg.press("#f-esp", "Enter"); pg.wait_for_timeout(300)
        n_esp = pg.evaluate("window.__atlas.nVis()")
        ok(0 < n_esp < total, f"{nome}: a espécie devia reduzir a contagem ({n_esp} de {total})")
        ok(pg.inner_text("#fb-esp-v") == "Sobreiro", f"{nome}: resumo da espécie")
        ok(pg.evaluate("document.getElementById('pop-esp').hidden"), f"{nome}: a janela da espécie devia fechar ao escolher")
        # filtro de idade (arrastar sobre as primeiras barras)
        pg.click("#fb-ida-b"); pg.wait_for_timeout(200)
        bx = pg.locator("#i-barras").bounding_box(); y = bx["y"] + bx["height"] / 2
        pg.mouse.move(bx["x"] + 5, y); pg.mouse.down(); pg.mouse.move(bx["x"] + bx["width"] * 0.25, y, steps=6); pg.mouse.up(); pg.wait_for_timeout(300)
        ok(pg.evaluate("window.__atlas.nVis()") < n_esp, f"{nome}: a idade devia reduzir a contagem")
        ok(pg.inner_text("#fb-ida-v").startswith("até"), f"{nome}: resumo da idade ({pg.inner_text('#fb-ida-v')})")
        pg.keyboard.press("Escape"); pg.mouse.click(vw * 0.6, vh * 0.3)  # sobre o palco (a 375 px o palco ocupa o topo; no painel o clique mudaria de vista); pg.wait_for_timeout(200)
        ok(pg.evaluate("document.getElementById('pop-ida').hidden"), f"{nome}: a janela da idade devia fechar")
        pg.click("#i-tudo"); pg.click("#f-esp-x"); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.nVis()") == total, f"{nome}: limpar os filtros devia repor {total}")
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
            if pg.evaluate("window.__atlas.estado().nome") in ("barras", "faixas", "diversidade", "novas", "copa", "equip"):
                ok(pg.evaluate("getComputedStyle(document.getElementById('fbar')).visibility") == "hidden", f"{nome}: a barra de filtros devia esconder-se nos gráficos")
            pg.click(".parte.on .vnav__s"); pg.wait_for_timeout(120)
        ok(n == 33, f"{nome}: esperava 33 vistas (32 + fontes), vi {n}")
        ok(not erros, f"{nome}: erros na consola: {erros[:3]}")
        pg.close()
    b.close()

print("OK" if not falhas else f"{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
