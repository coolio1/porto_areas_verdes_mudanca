"""Gera escolas/index.html (/escolas/): 8 polidesportivos descobertos de escolas e 9 ringues de bairros municipais (camadas à parte), a área a 15 minutos a pé de cada uma e quem lá vive.

Distância medida pela rede pedonal do OSM (não em linha recta) a 4,8 km/h, ou seja 1200 m. População:
a que `regra_303030/populacao.py` reparte pelos edifícios (GHS-POP 2020 calibrado ao Censos 2021), pelo
que só conta residentes dentro do concelho. Nas células de 100 m atravessadas pelo limite, a parte dos
edifícios dos concelhos vizinhos é retirada (`parte_do_porto`). Cada edifício entra pelo nó da rede mais próximo.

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
import rasterio
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, mapping
from shapely.ops import substring, unary_union

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path[:0] = [str(RAIZ), str(RAIZ / "regra_303030")]
from carto import aplicar_chave  # noqa: E402
from edificios import CAOP, DADOS, EXCLUIR, carregar, dentro_do_porto  # noqa: E402
from nav import get_nav  # noqa: E402
from populacao import CENSOS_2021, GHS_ZIP, NAO_RESIDENCIAL  # noqa: E402

VEL = 80        # metros por minuto (4,8 km/h)
LIMITE = 15 * VEL

POLIDESPORTIVOS = [  # coordenadas dadas pelo utilizador
    ("Escola da Areosa", 41.17623057617762, -8.590254169688585),
    ("Escola Manoel de Oliveira", 41.16869854852353, -8.66689152926019),
    ("Escola António Nobre", 41.167473096143176, -8.59933526166115),
    ("Escola Leonardo Coimbra", 41.157958725812904, -8.654349685205169),
    ("Escola do Viso", 41.17781844708981, -8.63999133976157),
    ("Escola Alexandre Herculano", 41.147736367306976, -8.593310778056194),
    ("Escola Secundária do Cerco", 41.1651991052279, -8.569040138722043),
    ("Escola Carolina Michaëlis", 41.15966943716564, -8.622858133533038),
]
RINGUES = [  # ringues municipais em bom estado e regularmente abertos (não são todos), idem
    ("Agra do Amial", 41.17664983671271, -8.60840815539716),
    ("Bom Pastor", 41.16823181947934, -8.613624876372008),
    ("Campo Alegre", 41.156507600480566, -8.635647893718133),
    ("Jardim Paulo Vallada", 41.152970858780904, -8.597536675864824),
    ("Lagarteiro", 41.15312336882645, -8.56726894850528),
    ("Pinheiro Torres", 41.153894224389646, -8.65455018820018),
    ("Ramalde", 41.16964641430853, -8.648635889447704),
    ("S. Tomé", 41.17849156442339, -8.611465687454684),
    ("Santa Luzia", 41.17436537878655, -8.624839794840119),
]
CAMADAS = [  # (título, como se conta, cor, sítios)
    ("Polidesportivos descobertos das escolas", ("polidesportivo marcado", "polidesportivos marcados"), "#2E5C94", POLIDESPORTIVOS),
    ("Ringues dos bairros municipais", ("ringue marcado", "ringues marcados"), "#A0560A", RINGUES),
]


def parte_do_porto(ed, porto):
    """Fracção da população da célula GHS-POP de cada edifício que é do Porto.

    populacao.py entrega a célula inteira aos edifícios do Porto; nas células do limite, parte dessa gente vive no
    concelho vizinho. A fracção é a área de implantação residencial do Porto sobre a de todos os da célula.
    """
    cache = DADOS / "edificios_vizinhos.gpkg"
    if not cache.exists():
        caixa = tuple(gpd.GeoSeries([porto.buffer(300)], crs=3763).to_crs(4326).total_bounds)
        v = gpd.read_file(DADOS / "portugal-latest.osm.pbf", layer="multipolygons", bbox=caixa,
                          where="building IS NOT NULL", engine="pyogrio")
        v = v[v.geom_type.isin(["Polygon", "MultiPolygon"])].to_crs(3763)
        v = v[v.intersects(porto.buffer(300))]
        v[["building", "geometry"]].to_file(cache, driver="GPKG")
    v = gpd.read_file(cache)
    v = v[~v["building"].isin(EXCLUIR) & ~v.geometry.representative_point().within(porto)]
    para = Transformer.from_crs(3763, "ESRI:54009", always_xy=True)
    with rasterio.open(f"/vsizip/{GHS_ZIP}/{GHS_ZIP.stem}.tif") as ghs:
        def celulas(g):
            p = g.geometry.representative_point()
            r, c = rasterio.transform.rowcol(ghs.transform, *para.transform(p.x.values, p.y.values))
            return np.asarray(r).astype(np.int64) * 100000 + np.asarray(c)
        cd, cf = celulas(ed), celulas(v)
    peso = lambda g: np.where(g["building"].isin(NAO_RESIDENCIAL), 0.0, g.geometry.area.values)
    dentro = pd.Series(peso(ed) * dentro_do_porto(ed)).groupby(cd).sum()
    fora = pd.Series(peso(v)).groupby(cf).sum().reindex(dentro.index, fill_value=0.0)
    parte = (dentro / (dentro + fora)).where(dentro + fora > 0, 1.0)
    return parte.reindex(cd).values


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
    caop = gpd.read_file(CAOP)
    porto = caop[caop["dtmn"] == "1312"].to_crs(3763).geometry.iloc[0]
    antes = pop
    pop = np.where(dentro_do_porto(ed), pop * parte_do_porto(ed, porto), 0.0)
    pop = pop * CENSOS_2021 / pop.sum()
    print(f"população deslocada pela correcção do limite: {np.abs(pop - antes).sum() / 2:.0f} hab")
    pt = ed.geometry.representative_point()
    afast, perto = arvore.query(np.column_stack([pt.x, pt.y]))
    no_ed = [nos[k] for k in perto]

    para = Transformer.from_crs(4326, 3763, always_xy=True)
    camadas, grupos, bit = [], np.zeros(len(ed), np.int64), 0  # grupos: um bit por sítio, das duas camadas
    for titulo, contagem, cor, locais in CAMADAS:
        sitios, desta = [], 0
        print(titulo)
        for nome, lat, lon in locais:
            x, y = para.transform(lon, lat)
            desvio, k = arvore.query((x, y))
            d = alcance(G, nos[k], float(desvio))
            dist = np.array([d.get(n, np.inf) for n in no_ed]) + afast
            dentro = dist <= LIMITE
            grupos |= dentro.astype(np.int64) << bit
            desta |= 1 << bit
            sitios.append({"nome": nome, "lat": lat, "lon": lon, "bit": 1 << bit,
                           "pop": int(round(pop[dentro].sum())), "area": geojson(area(G, d))})
            bit += 1
            print(f"  {nome}: {sitios[-1]['pop']} hab (a {desvio:.0f} m da rede)")
        total = pop[(grupos & desta) > 0].sum()
        print(f"  total sem repetições: {total:.0f} hab ({100 * total / CENSOS_2021:.1f} % do concelho)")
        camadas.append({"titulo": titulo, "um": contagem[0], "varios": contagem[1], "cor": cor, "sitios": sitios})
    poli, ring = (sum(s["bit"] for s in c["sitios"]) for c in camadas)
    for rotulo, mascara in (("global", grupos > 0), ("polidesportivos além dos ringues", ((grupos & poli) > 0) & ((grupos & ring) == 0))):
        print(f"{rotulo}: {pop[mascara].sum():.0f} hab ({100 * pop[mascara].sum() / CENSOS_2021:.1f} %)")
    for s in camadas[0]["sitios"]:
        print(f"  {s['nome']} além dos ringues: {pop[((grupos & s['bit']) > 0) & ((grupos & ring) == 0)].sum():.0f}")
    soma = pd.Series(pop).groupby(grupos).sum()  # população por combinação: a página soma as marcadas

    parques = json.loads((RAIZ / "acessibilidade" / "parques_porto.geojson").read_text(encoding="utf-8"))
    return {"camadas": camadas, "censos": CENSOS_2021,
            "grupos": [[int(m), round(float(v), 2)] for m, v in soma.items() if m], "parques": parques, "porto": geojson(porto.simplify(10))}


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
