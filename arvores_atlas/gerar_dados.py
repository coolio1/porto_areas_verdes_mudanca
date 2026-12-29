"""Atlas das árvores do Porto · passo 1: dados.

Entradas (descarregadas uma vez para `arvores_atlas/dados/`, gitignored; idempotente):
  · arvoredo.csv        Câmara do Porto, «Identificação e caracterização do arvoredo» (todas as árvores do domínio público)
  · classificadas.csv   Câmara do Porto, «árvores classificadas» (diploma, tutela, data)
  · ruas.json           OSM (Overpass), vias do Porto
  · CAOP 2025           `CAOP_Continente_2025-gpkg` (concelho 1312 e freguesias)
Saída: `arvores_atlas/saida/dados.json` (coordenadas em metros EPSG:3763, relativas ao canto SW do concelho).

Correr com o venv %USERPROFILE%\\Dados\\Porto Verde\\venv:  python arvores_atlas/gerar_dados.py
Cálculos só dentro do concelho (CAOP 2025, dtmn 1312): árvore fora do limite = excluída e contada no log.
"""
import csv
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

import geopandas as gpd
import numpy as np
from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

RAIZ = Path(__file__).resolve().parents[1]
DADOS = Path(__file__).resolve().parent / "dados"
SAIDA = Path(__file__).resolve().parent / "saida"
CAOP = RAIZ / "CAOP_Continente_2025-gpkg" / "Continente_CAOP2025.gpkg"
UA = "mapas-abertos/1.0"
URL_ARVOREDO = ("https://dadosabertos.cm-porto.pt/dataset/7177befc-9e19-11f1-84ed-6abdb6d5cf34/resource/"
                "ed573cc6-3c01-462d-b136-f6a4d059e9a6/download/identificacao-e-caracterizacao-do-arvoredo-do-municipio-do-porto.csv")
URL_CLASSIF = ("https://dadosabertos.cm-porto.pt/dataset/7168f1b8-9e19-11f1-84ed-6abdb6d5cf34/resource/"
               "ff1b7e4f-1fba-43e2-b80e-89b5d8d327e6/download/identificacao-e-caracterizacao-das-arvores-classificadas-no-municipio-do-porto.csv")
OVERPASS = "https://overpass-api.de/api/interpreter"
CAIXA = "41.105,-8.705,41.195,-8.545"
Q_RUAS = ('[out:json][timeout:180];way["highway"~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential|'
          'living_street|pedestrian|service|motorway_link|trunk_link|primary_link|secondary_link|tertiary_link)$"]'
          f"({CAIXA});out geom;")
IDADES = ["0-10", "11-20", "21-30", "31-40", "41-50", "51-60", "61-70", "71-80", "81-100", "sup 100"]
ESTRADAS_EXCLUIDAS = {"motorway", "motorway_link", "trunk", "trunk_link", "service"}  # fora da densidade «junto a ruas»
# Espécies do anexo II do Decreto-Lei 92/2019 (Lista Nacional de Espécies Invasoras) presentes no inventário, só as
# invasoras em Portugal continental (as marcadas «*» no anexo são-no só nas regiões autónomas e ficam de fora:
# Acer pseudoplatanus, Tamarix gallica, Psidium cattleyanum). Texto do DR de 10/07/2019 (a Lei 25/2023 alterou os
# anexos II e III, mas a alteração conhecida é a exclusão do achigã). O eucalipto-comum NÃO consta do anexo II.
INVASORAS_DL92 = [r"^Acacia", r"^Acer negundo", r"^Albizia julibrissin", r"^Ailanthus altissima", r"^Robinia pseudoacacia",
                  r"^Gleditsia triacanthos", r"^Pittosporum undulatum", r"^Paulownia tomentosa"]
RAIO_RUA_M = float(os.environ.get("PV_RAIO_RUA", 15))  # árvore a ≤ 15 m de uma rua = árvore de rua (aproximação; o Plano de Arborização usa os troços de rua)


def descarregar(url, destino, post=None):
    """Descarrega só se não existir; exige HTTP 200 (nunca grava erro como dado)."""
    if destino.exists() and destino.stat().st_size > 1000:
        return
    DADOS.mkdir(exist_ok=True)
    req = urllib.request.Request(url, data=post, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=240) as r:
        if r.status != 200:
            sys.exit(f"{url}: HTTP {r.status}")
        destino.write_bytes(r.read())


def ler_csv(caminho):
    """CSV da CMP: aspas simples, campos com quebras de linha; última coluna = 'x,y' em EPSG:3763."""
    with open(caminho, encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh, quotechar="'")
        cab = next(rd)
        linhas = [r for r in rd if r and r[-1]]
    return cab, linhas


def genero(especie):
    return especie.split()[0] if especie else ""


def simpson(contagens):
    """Índice de Simpson (1 − Σp²): probabilidade de duas árvores sorteadas serem de grupos diferentes."""
    n = sum(contagens)
    return 0.0 if n < 2 else 1 - sum(c * (c - 1) for c in contagens) / (n * (n - 1))


def main():
    descarregar(URL_ARVOREDO, DADOS / "arvoredo.csv")
    descarregar(URL_CLASSIF, DADOS / "classificadas.csv")
    descarregar(OVERPASS, DADOS / "ruas.json", post=urllib.parse.urlencode({"data": Q_RUAS}).encode())

    fr = gpd.read_file(CAOP, layer="cont_freguesias", where="dtmnfr LIKE '1312%'").to_crs(3763)
    concelho = fr.union_all()
    x0, y0, x1, y1 = concelho.bounds

    # ---- árvores
    cab, linhas = ler_csv(DADOS / "arvoredo.csv")
    i_esp, i_com, i_ida = cab.index("Espécie da árvore"), cab.index("Nome comum"), cab.index("Idade da árvore")
    xy = np.array([[float(v) for v in r[-1].split(",")] for r in linhas])
    pts = gpd.GeoDataFrame({"i": range(len(linhas))}, geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]), crs=3763)
    j = gpd.sjoin(pts, fr[["dtmnfr", "freguesia", "geometry"]], predicate="within", how="inner")
    j = j.drop_duplicates("i").sort_values("i")
    print(f"árvores no CSV: {len(linhas)}; dentro do concelho: {len(j)}; fora (excluídas): {len(linhas) - len(j)}")
    idx = j["i"].to_numpy()
    especies = Counter(linhas[i][i_esp] or "(sem espécie)" for i in idx)
    lista_esp = [e for e, _ in especies.most_common()]
    cod_esp = {e: k for k, e in enumerate(lista_esp)}
    comum = {}
    for i in idx:
        comum.setdefault(linhas[i][i_esp] or "(sem espécie)", linhas[i][i_com])
    lista_fr = sorted(fr["freguesia"].tolist())
    cod_fr = {f: k for k, f in enumerate(lista_fr)}
    t_esp = np.array([cod_esp[linhas[i][i_esp] or "(sem espécie)"] for i in idx], dtype=np.uint16)
    t_ida = np.array([IDADES.index(linhas[i][i_ida]) if linhas[i][i_ida] in IDADES else 255 for i in idx], dtype=np.uint8)
    t_fr = np.array([cod_fr[f] for f in j["freguesia"]], dtype=np.uint8)
    tx = np.round(xy[idx, 0] - x0).astype(np.uint16)
    ty = np.round(xy[idx, 1] - y0).astype(np.uint16)

    # ---- ruas
    osm = json.loads((DADOS / "ruas.json").read_text(encoding="utf-8"))["elements"]
    tr = Transformer.from_crs(4326, 3763, always_xy=True)
    vias, tipos = [], []
    for e in osm:
        g = e.get("geometry")
        if e.get("type") != "way" or not g or len(g) < 2:
            continue
        xs, ys = tr.transform([p["lon"] for p in g], [p["lat"] for p in g])
        vias.append(LineString(zip(xs, ys)))
        tipos.append(e["tags"]["highway"])
    ruas = gpd.GeoDataFrame({"tipo": tipos}, geometry=vias, crs=3763)
    ruas["geometry"] = ruas.intersection(concelho)
    ruas = ruas[~ruas.geometry.is_empty & (ruas.geometry.length > 0)].reset_index(drop=True)

    # ---- densidade junto a ruas, por freguesia
    arv_geo = gpd.points_from_xy(xy[idx, 0], xy[idx, 1])
    arv_arv = STRtree(arv_geo)
    ruas["com_arvore"] = False
    ruas["amostras"] = 0
    cobertura = {}
    for k, rua in ruas.iterrows():           # amostra cada via de 10 em 10 m: a árvore mais próxima está a ≤ RAIO_RUA_M?
        g = rua.geometry
        partes = list(g.geoms) if hasattr(g, "geoms") else [g]
        amostras = [pt for p in partes if p.geom_type == "LineString"
                    for pt in (p.interpolate(d) for d in np.arange(0, p.length, 10.0))] or [g.representative_point()]
        com = arv_arv.query(np.array(amostras, dtype=object), predicate="dwithin", distance=RAIO_RUA_M)[0]
        cobertura[k] = (len(set(com.tolist())), len(amostras))
    ruas["com_arvore"] = [cobertura[k][0] / cobertura[k][1] >= 0.5 for k in ruas.index]
    ruas["frac"] = [round(cobertura[k][0] / cobertura[k][1], 2) for k in ruas.index]
    uteis = ruas[~ruas["tipo"].isin(ESTRADAS_EXCLUIDAS)]
    km_total = float(uteis.length.sum()) / 1000
    km_com = float(uteis[uteis["com_arvore"]].length.sum()) / 1000
    print(f"ruas (sem vias rápidas nem serviço): {km_total:.1f} km; com árvore a ≤{RAIO_RUA_M:.0f} m em ≥50 % da via: {km_com:.1f} km ({km_com / km_total:.1%})")
    perto = np.zeros(len(idx), dtype=bool)
    ru_arv = STRtree(uteis.geometry.tolist())
    perto[np.unique(ru_arv.query(arv_geo, predicate="dwithin", distance=RAIO_RUA_M)[0])] = True
    por_freg = []
    for f in lista_fr:
        poly = fr[fr["freguesia"] == f].geometry.iloc[0]
        km = uteis.intersection(poly).length.sum() / 1000
        m = t_fr == cod_fr[f]
        n = int(m.sum())
        gens = Counter(genero(lista_esp[e]) for e in t_esp[m])
        dom, dom_n = gens.most_common(1)[0]
        por_freg.append({
            "freguesia": f, "area_ha": round(poly.area / 1e4, 1), "arvores": n, "rua_km": round(km, 1),
            "junto_rua": int((m & perto).sum()), "por_100m": round((m & perto).sum() / (km * 10), 2) if km else 0,
            "genero_dominante": dom, "quota_dominante": round(dom_n / n, 3), "simpson": round(simpson(list(gens.values())), 3),
        })

    # ---- classificadas
    cab_c, lin_c = ler_csv(DADOS / "classificadas.csv")
    k = {c: cab_c.index(c) for c in cab_c}
    classificadas = []
    for r in lin_c:
        x, y = (float(v) for v in r[-1].split(","))
        if not concelho.contains(Point(x, y)):
            continue
        classificadas.append({
            "x": round(x - x0), "y": round(y - y0), "especie": r[k["Espécie da árvore"]], "comum": r[k["Nome comum"]],
            "idade": r[k["Idade da árvores"]], "tutela": r[k["Tutela"]].strip(), "tipologia": " ".join(r[k["Tipologia"]].split()),
            "diploma": r[k["Diploma legal"]].strip(), "data": r[k["Data de diploma"]].strip(),
        })
    print(f"classificadas no concelho: {len(classificadas)} de {len(lin_c)}")

    # ---- desenho das ruas (simplificadas a 3 m, inteiros relativos ao canto SW)
    desenho = {"principais_com": [], "principais_sem": [], "locais_com": [], "locais_sem": []}
    for _, rua in ruas.iterrows():
        chave = "principais" if rua["tipo"] in {"motorway", "trunk", "primary", "secondary", "tertiary"} else "locais"
        geoms = rua.geometry.geoms if hasattr(rua.geometry, "geoms") else [rua.geometry]
        for g in geoms:
            if g.geom_type != "LineString":
                continue
            c = np.round(np.array(g.simplify(3).coords) - [x0, y0]).astype(int).ravel().tolist()
            desenho[chave + ("_com" if rua["com_arvore"] else "_sem")].append(c)

    # ---- fronteiras das freguesias
    fronteiras = []
    for _, r in fr.iterrows():
        for pol in (r.geometry.geoms if hasattr(r.geometry, "geoms") else [r.geometry]):
            fronteiras.append({"f": cod_fr[r["freguesia"]], "c": np.round(np.array(pol.simplify(5).exterior.coords) - [x0, y0]).astype(int).ravel().tolist()})

    n = len(idx)
    saida = {
        "origem": {"x0": x0, "y0": y0, "largura": round(x1 - x0), "altura": round(y1 - y0)},
        "total": n, "fora": len(linhas) - len(j), "idades": IDADES,
        "especies": [{"nome": e, "comum": comum[e], "n": especies[e]} for e in lista_esp],
        "invasoras": [e for e in lista_esp if any(re.search(r, e) for r in INVASORAS_DL92)],
        "freguesias": lista_fr, "por_freguesia": por_freg,
        "arvores": {"x": tx.tolist(), "y": ty.tolist(), "esp": t_esp.tolist(), "idade": t_ida.tolist(), "fr": t_fr.tolist(), "rua": perto.astype(int).tolist()},
        "classificadas": classificadas, "ruas": desenho, "fronteiras": fronteiras,
        "rua_km_total": round(km_total, 1), "rua_km_com_arvore": round(km_com, 1),
        "junto_rua_total": int(perto.sum()),
    }
    SAIDA.mkdir(exist_ok=True)
    (SAIDA / "dados.json").write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"gravado {SAIDA / 'dados.json'} ({(SAIDA / 'dados.json').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
