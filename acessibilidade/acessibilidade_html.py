"""Phase 6 — geração do mapa HTML de acessibilidade a verde público (modelo: acessibilidade_verde.tpl.html)."""

import sys as _sys, os as _os; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from carto import aplicar_chave
import os
import sys
import json as _json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nav import get_nav
from html_comum import BASEMAPS, basemap_options, make_colored_png, render_template


def _js_src(abs_path, script_dir):
    """Devolve URL relativa para o HTML (com aspas) ou 'null' se ficheiro não existe."""
    if abs_path and os.path.exists(abs_path):
        return "'" + os.path.relpath(abs_path, script_dir).replace(os.sep, '/') + "'"
    return 'null'


def build_html(script_dir, layers_dir, parent_layers, bounds,
               verde_pub_path, verde_pago_path, acc_path, lowpop_path,
               muni_path, prox_path):
    """Gera acessibilidade_verde.html a partir das camadas PNG já calculadas."""
    print("\nA construir mapa...")

    # Gerar PNGs pré-coloridos (evita canvas CORS em file://)
    verde_pago_col = os.path.join(layers_dir, "verde_pago_colored.png")
    make_colored_png(verde_pago_path, verde_pago_col, "#D9642B")

    verde_priv_src = os.path.join(parent_layers, "interior_subsistente.png")
    verde_priv_col = os.path.join(parent_layers, "interior_subsistente_colored.png")
    make_colored_png(verde_priv_src, verde_priv_col, "#D6C496")

    muni_col = os.path.join(parent_layers, "municipios_colored.png")
    make_colored_png(muni_path, muni_col, "#444444")

    # URLs relativas para o HTML
    acc_js        = _js_src(acc_path,       script_dir)
    prox_js       = _js_src(prox_path,      script_dir)
    lowpop_js     = _js_src(lowpop_path,    script_dir)
    ghspop_js     = _js_src(os.path.join(parent_layers, "ghspop.png"), script_dir)
    verde_pago_js = _js_src(verde_pago_col, script_dir)
    verde_priv_js = _js_src(verde_priv_col, script_dir)
    muni_js       = _js_src(muni_col,       script_dir)

    parques_geojson_path = os.path.join(script_dir, "parques_porto.geojson")
    parques_geojson_str = "null"
    if os.path.exists(parques_geojson_path):
        with open(parques_geojson_path, "r", encoding="utf-8") as f:
            parques_geojson_str = f.read()
        _pdata = _json.loads(parques_geojson_str)
        n_parques = len(_pdata["features"])
        print(f"  Parques nomeados: {n_parques} carregados")
    else:
        n_parques = 0
        print("  AVISO: parques_porto.geojson não encontrado — correr criar_parques.py primeiro")

    html = render_template("acessibilidade_verde.tpl.html", {
        "NAV": get_nav('acessibilidade/acessibilidade_verde.html', depth=1),
        "BASEMAP_OPTIONS": basemap_options(),
        "BASEMAP0": BASEMAPS[0][1],
        "N_PARQUES": n_parques,
        "PARQUES": parques_geojson_str,
        "BOUNDS": bounds,
        "ACC": acc_js,
        "PROX": prox_js,
        "LOWPOP": lowpop_js,
        "VERDE_PRIV": verde_priv_js,
        "VERDE_PAGO": verde_pago_js,
        "MUNI": muni_js,
        "GHSPOP": ghspop_js,
        "BARRA": "\\",  # barra literal: o modelo tem escapes JS de Unicode (barra+u00fa, barra+u25B2) preservados como estavam
    })

    output = os.path.join(script_dir, "acessibilidade_verde.html")
    with open(output, "w", encoding="utf-8") as f:
        f.write(aplicar_chave(html))
    print(f"\nMapa guardado: {output}")
    print(f"Abrir no browser: file:///{output.replace(os.sep, '/')}")
