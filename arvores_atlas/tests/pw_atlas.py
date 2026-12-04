"""Teste de interacção do atlas (/arvores/) em file:// com Playwright (Edge, ou Chromium se não houver).
Corre:  python arvores_atlas/tests/pw_atlas.py   (precisa de `playwright`; gerar antes a página: python arvores_atlas/gerar_arvores.py)
Verifica: sem erros, sem rolagem horizontal, as 8 vistas percorrem-se pelo menu secundário, os filtros só abrem ao clicar,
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
        pg.evaluate("window.__atlas.ir(0)"); pg.wait_for_timeout(200)
        pg.fill("#f-esp", "sobreiro"); pg.press("#f-esp", "Enter"); pg.wait_for_timeout(300)
        n_esp = pg.evaluate("window.__atlas.nVis()")
        ok(0 < n_esp < total, f"{nome}: a espécie devia reduzir a contagem ({n_esp} de {total})")
        ok(pg.inner_text("#ff-esp").startswith("Sobreiro"), f"{nome}: resumo da espécie ({pg.inner_text('#ff-esp')})")
        ok(not pg.evaluate("document.getElementById('ficha-sel').hidden"), f"{nome}: a ficha da espécie devia aparecer")
        # o filtro persiste noutras vistas (Idades) e a idade soma-se
        pg.evaluate("window.__atlas.ir(1)"); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.nVis()") == n_esp, f"{nome}: o filtro de espécie devia persistir na vista Idades")
        pg.locator("#i-barras").scroll_into_view_if_needed(); bx = pg.locator("#i-barras").bounding_box(); y = bx["y"] + bx["height"] / 2
        pg.mouse.move(bx["x"] + 5, y); pg.mouse.down(); pg.mouse.move(bx["x"] + bx["width"] * 0.25, y, steps=6); pg.mouse.up(); pg.wait_for_timeout(300)
        ok(pg.evaluate("window.__atlas.nVis()") < n_esp, f"{nome}: a idade devia reduzir a contagem")
        ok(pg.inner_text("#ff-ida").startswith("até"), f"{nome}: resumo da idade ({pg.inner_text('#ff-ida')})")
        ok(not pg.evaluate("document.getElementById('filtros').hidden"), f"{nome}: a tira de filtros devia aparecer")
        pg.click("#ff-ida"); pg.click("#ff-esp"); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.nVis()") == total, f"{nome}: limpar os filtros devia repor {total}")
        ok(pg.evaluate("document.getElementById('filtros').hidden"), f"{nome}: a tira devia esconder-se")
        # género e invasoras pelas réguas (um só filtro de cada vez)
        pg.evaluate("window.__atlas.ir(0)"); pg.wait_for_timeout(200)
        pg.click('#lista-gen button >> nth=2'); pg.wait_for_timeout(200)
        n_gen = pg.evaluate("window.__atlas.nVis()")
        ok(0 < n_gen < total, f"{nome}: o género devia reduzir a contagem ({n_gen})")
        ok("Platanus" in pg.inner_text("#ficha-sel"), f"{nome}: ficha do género sem «Platanus»")
        pg.click('#lista-gen button:last-child'); pg.wait_for_timeout(200)
        ok(0 < pg.evaluate("window.__atlas.nVis()") < n_gen, f"{nome}: as invasoras substituem o género")
        pg.click("#f-esp-x"); pg.wait_for_timeout(200)
        ok(pg.evaluate("window.__atlas.nVis()") == total, f"{nome}: limpar devia repor {total}")
        # percurso pelas 8 vistas pelo menu secundário e pela página de fontes
        ok(pg.locator("#menu button").count() == 8, f"{nome}: o menu devia ter 8 vistas")
        ok(pg.locator(".vnav, .dots, .gsel, .ico, img.foto").count() == 0, f"{nome}: restos de ícones, fotos ou pontos")
        hashes = []
        for k in range(8):
            pg.click(f"#menu button >> nth={k}"); pg.wait_for_timeout(150)
            hashes.append(pg.evaluate("location.hash"))
            ok(pg.evaluate(f"document.querySelectorAll('#menu button')[{k}].getAttribute('aria-selected')") == "true", f"{nome}: vista {k} não ficou activa")
            ok(pg.evaluate("document.querySelector('.parte.on .passo').innerText.length") > 40, f"{nome}: vista {k} sem texto")
            ok(not pg.evaluate("document.documentElement.scrollWidth > innerWidth"), f"{nome}: rolagem horizontal na vista {k}")
        ok(len(set(hashes)) == 8, f"{nome}: o URL devia mudar em cada vista ({hashes})")
        pg.click("#b-fontes"); pg.wait_for_timeout(150)
        ok(pg.evaluate("location.hash") == "#fontes" and pg.inner_text("#b-fontes").startswith("←"), f"{nome}: Fontes devia abrir e o botão voltar")
        pg.click("#b-fontes"); pg.wait_for_timeout(150)
        ok(pg.evaluate("location.hash") == "#casos", f"{nome}: voltar devia regressar à vista anterior")
        ok(not erros, f"{nome}: erros na consola: {erros[:3]}")
        pg.close()
    b.close()

print("OK" if not falhas else f"{len(falhas)} falha(s)")
sys.exit(1 if falhas else 0)
