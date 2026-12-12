"""Gera conversao_verde.html a partir das layers de candidatos a conversao (modelo: conversao_verde.tpl.html)."""
import sys as _sys, os as _os; _sys.path.insert(0, _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
from carto import aplicar_chave
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nav import get_nav
from html_comum import BASEMAPS, basemap_options, make_colored_png, render_template


def build_html(script_dir, layers_dir, parent_layers_dir, geojson, pct_actual, pct, target_pct, bounds,
               sfca_actual_pct=None, sfca_sim_pct=None):
    """Constroi mapa HTML de candidatos a conversao e escreve para script_dir."""

    # PNGs coloridos para camadas de contexto (sem extracção de máscara via canvas)
    make_colored_png(
        os.path.join(parent_layers_dir, "municipios.png"),
        os.path.join(parent_layers_dir, "municipios_colored.png"),
        "#444444"
    )

    if pct_actual is None or pct is None:
        raise ValueError("pct_actual e pct são obrigatórios para gerar o mapa de conversão")

    sfca_actual_label = f"{sfca_actual_pct:.1f}%" if sfca_actual_pct is not None else "actual"
    sfca_sim_label    = f"{sfca_sim_pct:.1f}%"    if sfca_sim_pct    is not None else "simulado"

    geojson_str = json.dumps(geojson, ensure_ascii=False)

    parques_geojson_str = "null"
    parques_path = os.path.join(script_dir, "parques_porto.geojson")
    if os.path.exists(parques_path):
        with open(parques_path, "r", encoding="utf-8") as _f:
            parques_geojson_str = _f.read()

    def js_path(abs_path, rel_url):
        return f"'{rel_url}'" if os.path.exists(abs_path) else "null"

    prox_sim_js  = js_path(os.path.join(layers_dir, "proximidade_simulada.png"),    "layers/proximidade_simulada.png")
    prox_act_js  = js_path(os.path.join(layers_dir, "proximidade_300m.png"),         "layers/proximidade_300m.png")
    sfca_sim_js  = js_path(os.path.join(layers_dir, "acessibilidade_2sfca_sim.png"), "layers/acessibilidade_2sfca_sim.png")
    sfca_act_js  = js_path(os.path.join(layers_dir, "acessibilidade_2sfca.png"),     "layers/acessibilidade_2sfca.png")
    lowpop_js    = js_path(os.path.join(layers_dir, "baixa_densidade.png"),           "layers/baixa_densidade.png")
    muni_js      = js_path(os.path.join(parent_layers_dir, "municipios_colored.png"), "../layers/municipios_colored.png")

    html = render_template("conversao_verde.tpl.html", {
        "NAV": get_nav('acessibilidade/conversao_verde.html', depth=1),
        "TARGET_PCT": f"{target_pct:.0f}",
        "BASEMAP_OPTIONS": basemap_options(),
        "BASEMAP0": BASEMAPS[0][1],
        "GEOJSON": geojson_str,
        "PARQUES": parques_geojson_str,
        "BOUNDS": bounds,
        "PROX_SIM": prox_sim_js,
        "PROX_ACT": prox_act_js,
        "SFCA_SIM": sfca_sim_js,
        "SFCA_ACT": sfca_act_js,
        "LOWPOP": lowpop_js,
        "MUNI": muni_js,
        "PCT_ACTUAL": f"{pct_actual:.0f}",
        "PCT": f"{pct:.0f}",
        "SFCA_ACTUAL_LABEL": sfca_actual_label,
        "SFCA_SIM_LABEL": sfca_sim_label,
    })

    output_path = os.path.join(script_dir, "conversao_verde.html")
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(aplicar_chave(html))

    print(f"\nMapa gerado: {output_path}")
    print(f"  Tamanho: {os.path.getsize(output_path) // 1024} KB")
    print("\nConcluido.")
