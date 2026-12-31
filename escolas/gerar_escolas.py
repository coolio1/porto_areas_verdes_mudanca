"""Gera escolas/index.html (/escolas/): 8 escolas, a área a 15 minutos a pé de cada uma e quem lá vive.

Distância medida pela rede pedonal do OSM (não em linha recta) a 4,8 km/h, ou seja 1200 m. População:
a que `regra_303030/populacao.py` reparte pelos edifícios (GHS-POP 2020 calibrado ao Censos 2021), pelo
que só conta residentes dentro do concelho. Cada edifício entra pelo nó da rede mais próximo.

Correr com o venv %USERPROFILE%\\Dados\\Porto Verde\\venv:  python escolas/gerar_escolas.py
"""
import json
import pickle
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import geopandas as gpd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import substring, unary_union

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "regra_303030")]
from carto import aplicar_chave  # noqa: E402
from edificios import CAOP, DADOS, carregar  # noqa: E402
from nav import get_nav  # noqa: E402
from populacao import CENSOS_2021  # noqa: E402

VEL = 80        # metros por minuto (4,8 km/h)
LIMITE = 15 * VEL

ESCOLAS = [  # coordenadas dadas pelo utilizador
    ("Escola da Areosa", 41.17623057617762, -8.590254169688585),
    ("Escola Manoel de Oliveira", 41.16869854852353, -8.66689152926019),
    ("Escola António Nobre", 41.167473096143176, -8.59933526166115),
    ("Escola Leonardo Coimbra", 41.157958725812904, -8.654349685205169),
    ("Escola do Viso", 41.17781844708981, -8.63999133976157),
    ("Escola Alexandre Herculano", 41.147736367306976, -8.593310778056194),
    ("Escola Secundária do Cerco", 41.1651991052279, -8.569040138722043),
    ("Escola Carolina Michaëlis", 41.15966943716564, -8.622858133533038),
]


def alcance(G, origem, desvio):
    """Distância a pé (m) da escola a cada nó até LIMITE; `desvio` = da escola ao nó de partida."""
    d = nx.single_source_dijkstra_path_length(G, origem, cutoff=LIMITE - desvio, weight="length")
    return {n: v + desvio for n, v in d.items()}


def area(G, d):
    """Polígono das ruas alcançadas (troços parciais incluídos), alargado 50 m e sem buracos pequenos."""
    linhas = []
    for u, v, L in G.edges(d, data="length"):
        a = (G.nodes[u]["x"], G.nodes[u]["y"])
        b = (G.nodes[v]["x"], G.nodes[v]["y"])
        troco = LineString([a, b])
        for no, linha in ((u, troco), (v, LineString([b, a]))):
            resto = LIMITE - d.get(no, LIMITE)
            if resto > 0:
                linhas.append(substring(linha, 0, min(resto, linha.length)))
    g = unary_union([l.buffer(50, quad_segs=3) for l in linhas]).simplify(12)
    partes = getattr(g, "geoms", [g])
    return unary_union([Polygon(p.exterior, [i for i in p.interiors if Polygon(i).area > 40_000]) for p in partes])


def geojson(g):
    """Geometria EPSG:3763 → GeoJSON WGS84 com 5 casas."""
    w = gpd.GeoSeries([g], crs=3763).to_crs(4326).iloc[0]
    return json.loads(json.dumps(mapping(w)), parse_float=lambda s: round(float(s), 5))


def calcular():
    with open(DADOS / "rede_pedonal.pkl", "rb") as f:
        G = pickle.load(f)  # ficheiro nosso, gerado por regra_303030/obter_pbf.py
    nos = list(G.nodes)
    arvore = cKDTree(np.array([(G.nodes[n]["x"], G.nodes[n]["y"]) for n in nos]))

    ed = carregar()
    pop = pd.read_csv(DADOS / "populacao_edificios.csv").set_index("idx")["pop"].reindex(ed.index)
    if pop.isna().any():
        raise SystemExit("populacao_edificios.csv não corresponde aos edifícios: correr regra_303030/populacao.py")
    pop = pop.values
    pt = ed.geometry.representative_point()
    afast, i = arvore.query(np.column_stack([pt.x, pt.y]))
    no_ed = [nos[k] for k in i]

    para = Transformer.from_crs(4326, 3763, always_xy=True)
    escolas, areas, uniao = [], [], np.zeros(len(ed), bool)
    for nome, lat, lon in ESCOLAS:
        x, y = para.transform(lon, lat)
        desvio, k = arvore.query((x, y))
        d = alcance(G, nos[k], float(desvio))
        dist = np.array([d.get(n, np.inf) for n in no_ed]) + afast
        dentro = dist <= LIMITE
        uniao |= dentro
        poly = area(G, d)
        areas.append(poly)
        escolas.append({"nome": nome, "lat": lat, "lon": lon, "pop": int(round(pop[dentro].sum())), "area": geojson(poly)})
        print(f"{nome}: {escolas[-1]['pop']} hab (escola a {desvio:.0f} m da rede)")
    total = int(round(pop[uniao].sum()))
    print(f"total sem repetições: {total} hab ({100 * total / CENSOS_2021:.1f} % do concelho)")

    caop = gpd.read_file(CAOP)
    porto = caop[caop["dtmn"] == "1312"].to_crs(3763).geometry.iloc[0]
    parques = json.loads((RAIZ / "acessibilidade" / "parques_porto.geojson").read_text(encoding="utf-8"))
    return {"escolas": escolas, "total": total, "censos": CENSOS_2021, "parques": parques,
            "uniao": geojson(unary_union(areas)), "porto": geojson(porto.simplify(10))}


def main():
    dados = calcular()
    html = (AQUI / "modelo.tpl.html").read_text(encoding="utf-8")
    html = (html.replace("/*CSS*/", (RAIZ / "mapa_unico" / "src" / "estilo.css").read_text(encoding="utf-8"))
            .replace("<!--NAV-->", get_nav("escolas/", depth=1, menu="barra",
                                           fontes="OpenStreetMap, GHS-POP, Censos 2021, CAOP 2025"))
            .replace("/*DADOS*/null", json.dumps(dados, ensure_ascii=False, separators=(",", ":"))))
    (AQUI / "index.html").write_text(aplicar_chave(html), encoding="utf-8")
    print("escolas/index.html", (AQUI / "index.html").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
