"""Atlas das árvores · passo 1b: análises extra, por cima de `saida/dados.json`.

Escreve `arvores_atlas/saida/extras.json` (o `gerar_arvores.py` junta-o aos dados da página):
  · diversidade   regra 30-20-10 por freguesia (espécie ≤ 10 %, género ≤ 20 %; a família, 30 %, fica de fora: sem fonte)
  · novas         árvores de 0-10 anos (ainda sem copa) por freguesia
  · equipamentos  escolas, creches e hospitais (OSM) com as árvores do inventário a ≤ RAIO_EQUIP_M
  · casos         casos «arvores» de Horrores e sucessos (`_casos/*.md`) dentro do concelho
  · copa          cobertura de copa real (LiDAR, `regra_303030/copa.py`) por freguesia e por troço de rua
Correr com o venv %USERPROFILE%\\Dados\\Porto Verde\\venv:  python arvores_atlas/gerar_extras.py   (precisa de `S:\\3 30 300\\dados\\copa`)
Cálculos só dentro do concelho (CAOP 2025, dtmn 1312).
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
import rasterio
from pyproj import Transformer
from rasterio import features
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_dados as g

RAIZ, DADOS, SAIDA = g.RAIZ, g.DADOS, g.SAIDA
COPA_DIR = Path(os.environ.get("PV_REGRA_DADOS", r"S:\3 30 300\dados")) / "copa"
FOLHAS = COPA_DIR.parent / "copa_folhas.csv"
RAIO_EQUIP_M = 50          # árvore a ≤ 50 m do edifício/recinto de um equipamento (escolha declarada na página)
PX = 2.0                   # m, resolução do mosaico de copa (4 × 4 px de 50 cm)
JANELA_RUA = 2             # ± px (5 × 5 px = 10 m) à volta de cada amostra de rua
CLASSES_COPA = (10.0, 30.0)  # % de copa: < 10 «quase nenhuma», 10-30 «alguma», ≥ 30 «boa»
OVERPASS_ESPELHOS = ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
                     "https://overpass.kumi.systems/api/interpreter")
Q_EQUIP = ('[out:json][timeout:120];(nwr["amenity"~"^(school|kindergarten|childcare|hospital|college)$"]'
           '(41.105,-8.705,41.195,-8.545););out geom tags;')
ROT_EQUIP = {"school": "Escola", "kindergarten": "Jardim de infância", "childcare": "Creche", "hospital": "Hospital", "college": "Escola superior"}


def escalares(cabecalho):
    """Campos escalares de topo do front matter (sem YAML): `chave: valor`, sem aninhados nem listas."""
    fm = {}
    for linha in cabecalho.splitlines():
        m = re.match(r"^([a-z_]+):\s*(.*)$", linha)
        if not m or not m.group(2) or m.group(2).startswith(("{", "[")):
            continue
        v = m.group(2).strip()
        if len(v) > 1 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        elif v in ("true", "false"):
            v = v == "true"
        else:
            try:
                v = float(v) if "." in v else int(v)
            except ValueError:
                pass
        fm[m.group(1)] = v
    return fm


def equipamentos_osm():
    cache = DADOS / "equipamentos.json"
    if cache.exists() and cache.stat().st_size > 1000:
        return json.loads(cache.read_text(encoding="utf-8"))["elements"]
    corpo = urllib.parse.urlencode({"data": Q_EQUIP}).encode()
    for url in OVERPASS_ESPELHOS:
        try:
            r = urllib.request.Request(url, data=corpo, headers={"User-Agent": g.UA})
            with urllib.request.urlopen(r, timeout=240) as f:
                if f.status != 200:
                    continue
                txt = f.read()
            d = json.loads(txt)
            if d.get("elements"):
                cache.write_bytes(txt)
                return d["elements"]
        except Exception as e:  # noqa: BLE001
            print("Overpass", url, e)
    sys.exit("sem resposta do Overpass para os equipamentos")


def casos_arvores(concelho, x0, y0):
    t = Transformer.from_crs(4326, 3763, always_xy=True)
    out = []
    for p in sorted((RAIZ / "_casos").glob("*.md")):
        txt = p.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---", txt, re.S)
        if not m:
            continue
        fm = escalares(m.group(1))
        if fm.get("tipo") != "arvores" or "lat" not in fm:
            continue
        x, y = t.transform(fm["lon"], fm["lat"])
        if not concelho.contains(Point(x, y)):
            continue
        out.append({"x": round(x - x0), "y": round(y - y0), "slug": p.stem, "titulo": fm.get("titulo") or fm.get("title"),
                    "ano": fm.get("ano"), "galeria": fm.get("galeria"), "aprox": bool(fm.get("aproximada"))})
    return out


def mosaico_copa(x0, y0, x1, y1):
    """Fracção de copa (0-1) em células de PX m, NaN onde não há dados fiáveis; folhas «más» ignoradas."""
    mas = set()
    with open(FOLHAS, encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["ma"] == "1":
                mas.add(r["folha"].split("-")[2] + "-" + r["folha"].split("-")[3])
    nx, ny = int(np.ceil((x1 - x0) / PX)), int(np.ceil((y1 - y0) / PX))
    copa = np.full((ny, nx), np.nan, np.float32)
    soma_edif = np.zeros((ny, nx), np.float32)
    n_ign = 0
    for tif in sorted(COPA_DIR.glob("copa-*.tif")):
        if "-".join(tif.stem.split("-")[1:3]) in mas:
            n_ign += 1
            continue
        with rasterio.open(tif) as s:
            a = s.read(1)
            b = s.bounds
        f = int(round(PX / 0.5))
        h, w = a.shape[0] // f * f, a.shape[1] // f * f
        blocos = a[:h, :w].reshape(h // f, f, w // f, f).swapaxes(1, 2).reshape(h // f, w // f, f * f)
        valido = (blocos != 255).sum(axis=2)
        copa_n = (blocos == 1).sum(axis=2)
        edif_n = (blocos == 2).sum(axis=2)
        frac = np.where(valido >= f * f // 2, copa_n / np.maximum(valido, 1), np.nan).astype(np.float32)
        c0 = int(round((b.left - x0) / PX))
        r0 = int(round((y1 - b.top) / PX))
        hh, ww = frac.shape
        rs, cs = max(r0, 0), max(c0, 0)
        re_, ce = min(r0 + hh, ny), min(c0 + ww, nx)
        if re_ <= rs or ce <= cs:
            continue
        sub = frac[rs - r0:re_ - r0, cs - c0:ce - c0]
        cur = copa[rs:re_, cs:ce]
        copa[rs:re_, cs:ce] = np.where(np.isnan(cur), sub, np.where(np.isnan(sub), cur, np.maximum(cur, sub)))
        soma_edif[rs:re_, cs:ce] = (edif_n / np.maximum(valido, 1))[rs - r0:re_ - r0, cs - c0:ce - c0]
    print(f"copa: {len(list(COPA_DIR.glob('copa-*.tif')))} folhas, {n_ign} ignoradas por «más»; mosaico {nx}×{ny} a {PX} m")
    return copa, soma_edif


def main():
    d = json.loads((SAIDA / "dados.json").read_text(encoding="utf-8"))
    o = d["origem"]
    x0, y0 = o["x0"], o["y0"]
    N = d["total"]
    A = d["arvores"]
    esp, fregs = d["especies"], d["freguesias"]
    te, tf, ti = np.array(A["esp"]), np.array(A["fr"]), np.array(A["idade"])
    tx, ty = np.array(A["x"], float) + x0, np.array(A["y"], float) + y0
    fr = g.gpd.read_file(g.CAOP, layer="cont_freguesias", where="dtmnfr LIKE '1312%'").to_crs(3763)
    concelho = fr.union_all()
    poly = {f: fr[fr["freguesia"] == f].geometry.iloc[0] for f in fregs}
    gen_de = np.array([g.genero(e["nome"]) for e in esp])
    extras = {}

    # ---- 30-20-10 (espécie ≤ 10 %, género ≤ 20 %) e árvores de 0-10 anos, por freguesia
    div, nov = [], []
    for k, f in enumerate(fregs):
        m = tf == k
        n = int(m.sum())
        ce = Counter(te[m].tolist())
        cg = Counter(gen_de[te[m]].tolist())
        (e1, n1), = ce.most_common(1)
        (g1, ng1), = cg.most_common(1)
        div.append({"freguesia": f, "arvores": n, "esp_top": esp[e1]["nome"], "esp_top_comum": esp[e1]["comum"].split(";")[0],
                    "esp_top_pct": round(100 * n1 / n, 1), "gen_top": g1, "gen_top_pct": round(100 * ng1 / n, 1),
                    "esp_acima_10": sum(1 for c in ce.values() if c / n > 0.10), "gen_acima_20": sum(1 for c in cg.values() if c / n > 0.20)})
        comida = int(((ti == 0) & m).sum())
        nov.append({"freguesia": f, "arvores": n, "novas": comida, "pct": round(100 * comida / n, 1)})
    ce_t, cg_t = Counter(te.tolist()), Counter(gen_de[te].tolist())
    extras["diversidade"] = {"por_freguesia": div,
                             "cidade": {"esp_top": esp[ce_t.most_common(1)[0][0]]["nome"], "esp_top_pct": round(100 * ce_t.most_common(1)[0][1] / N, 1),
                                        "gen_top": cg_t.most_common(1)[0][0], "gen_top_pct": round(100 * cg_t.most_common(1)[0][1] / N, 1),
                                        "esp_acima_10": sum(1 for c in ce_t.values() if c / N > 0.10), "gen_acima_20": sum(1 for c in cg_t.values() if c / N > 0.20)}}
    n0 = int((ti == 0).sum())
    extras["novas"] = {"por_freguesia": nov, "cidade": {"novas": n0, "pct": round(100 * n0 / N, 1), "sem_classe": int((ti == 255).sum())}}

    # ---- escolas, creches e hospitais
    arv_geo = gpd.points_from_xy(tx, ty)
    arv_tree = STRtree(arv_geo)
    tr = Transformer.from_crs(4326, 3763, always_xy=True)
    eq, areas = [], []        # areas: (tipo, nome, geometria) dos recintos já aceites; nós só entram se não estiverem num recinto igual
    cand = []
    for e in equipamentos_osm():
        tags = e.get("tags", {})
        if e["type"] == "node":
            x, y = tr.transform(e["lon"], e["lat"])
            geom = Point(x, y)
        else:
            pts = []
            for gp in ([e["geometry"]] if e["type"] == "way" else [m["geometry"] for m in e.get("members", []) if m.get("geometry")]):
                xs, ys = tr.transform([q["lon"] for q in gp], [q["lat"] for q in gp])
                pts.append(list(zip(xs, ys)))
            if not pts:
                continue
            todos = [q for l in pts for q in l]
            geom = Polygon(pts[0]) if e["type"] == "way" and len(pts[0]) >= 4 and pts[0][0] == pts[0][-1] else gpd.GeoSeries([Point(q) for q in todos]).union_all().convex_hull
            if not geom.is_valid:
                geom = geom.buffer(0)
        cand.append((0 if geom.geom_type != "Point" else 1, tags, geom))
    for _, tags, geom in sorted(cand, key=lambda c: c[0]):      # recintos antes de nós
        rp = geom.representative_point()
        if not concelho.contains(rp):
            continue
        tipo = tags["amenity"]
        if geom.geom_type == "Point" and any(a_t == tipo and a_g.distance(geom) < 30 for a_t, _, a_g in areas):
            continue
        if geom.geom_type != "Point" and any(a_t == tipo and a_g.distance(geom) < 1 and a_n == tags.get("name", "") for a_t, a_n, a_g in areas):
            continue
        areas.append((tipo, tags.get("name", ""), geom))
        n50 = len(arv_tree.query(geom, predicate="dwithin", distance=RAIO_EQUIP_M))
        eq.append({"x": round(rp.x - x0), "y": round(rp.y - y0), "nome": tags.get("name", ""), "tipo": ROT_EQUIP[tipo], "n": int(n50), "_g": geom})
    # ---- casos de árvores (Horrores e sucessos)
    extras["casos"] = casos_arvores(concelho, x0, y0)

    # ---- copa real (LiDAR)
    xmin, ymin, xmax, ymax = concelho.bounds
    copa, _ = mosaico_copa(x0, y0, x0 + o["largura"], y0 + o["altura"])
    ny, nx = copa.shape
    tfm = rasterio.transform.from_origin(x0, y0 + ny * PX, PX, PX)
    cop_f = []
    for k, f in enumerate(fregs):
        mk = features.rasterize([(poly[f], 1)], out_shape=copa.shape, transform=tfm, fill=0, dtype="uint8").astype(bool)
        val = copa[mk]
        val = val[~np.isnan(val)]
        area_ha = mk.sum() * PX * PX / 1e4
        cob = round(100 * float(val.mean()), 1) if len(val) else None
        cop_f.append({"freguesia": f, "copa_pct": cob, "cobertura_dados_pct": round(100 * len(val) / max(mk.sum(), 1), 1), "area_ha": round(area_ha, 1)})
    mk_all = features.rasterize([(concelho, 1)], out_shape=copa.shape, transform=tfm, fill=0, dtype="uint8").astype(bool)
    va = copa[mk_all]
    va = va[~np.isnan(va)]
    # copa real à volta de cada equipamento: dentro do recinto (só para áreas) e no recinto + RAIO_EQUIP_M
    def copa_em(geom):
        minx, miny, maxx, maxy = geom.bounds
        c0, c1 = max(int((minx - x0) // PX), 0), min(int((maxx - x0) // PX) + 1, nx)
        r0, r1 = max(int((y0 + ny * PX - maxy) // PX), 0), min(int((y0 + ny * PX - miny) // PX) + 1, ny)
        if c1 <= c0 or r1 <= r0:
            return None
        jan = copa[r0:r1, c0:c1]
        t = rasterio.transform.from_origin(x0 + c0 * PX, y0 + ny * PX - r0 * PX, PX, PX)
        m = features.rasterize([(geom, 1)], out_shape=jan.shape, transform=t, fill=0, dtype="uint8").astype(bool)
        v = jan[m]
        v = v[~np.isnan(v)]
        return round(100 * float(v.mean()), 1) if len(v) >= 4 else None
    for q in eq:
        gm = q.pop("_g")
        q["copa_50"] = copa_em(gm.buffer(RAIO_EQUIP_M))
        q["copa_in"] = copa_em(gm) if gm.geom_type != "Point" and gm.area > 200 else None
    por_tipo = {}
    for t in sorted({q["tipo"] for q in eq}):
        l = [q for q in eq if q["tipo"] == t]
        por_tipo[t] = {"n": len(l), "sem_arvore": sum(1 for q in l if q["n"] == 0), "ate_5": sum(1 for q in l if q["n"] < 5),
                         "copa_mediana_50": round(float(np.median([q["copa_50"] for q in l if q["copa_50"] is not None])), 1), "abaixo_10": sum(1 for q in l if q["copa_50"] is not None and q["copa_50"] < 10)}
    extras["equipamentos"] = {"raio": RAIO_EQUIP_M, "lista": eq, "por_tipo": por_tipo,
                              "total": len(eq), "sem_arvore": sum(1 for q in eq if q["n"] == 0),
                              "copa_mediana_50": round(float(np.median([q["copa_50"] for q in eq if q["copa_50"] is not None])), 1)}

    # troços de rua: amostra de 10 em 10 m, fracção de copa numa janela de 10 m
    osm = json.loads((DADOS / "ruas.json").read_text(encoding="utf-8"))["elements"]
    vias, tipos = [], []
    for e in osm:
        gg = e.get("geometry")
        if e.get("type") != "way" or not gg or len(gg) < 2:
            continue
        xs, ys = tr.transform([p["lon"] for p in gg], [p["lat"] for p in gg])
        vias.append(LineString(zip(xs, ys)))
        tipos.append(e["tags"]["highway"])
    ruas = gpd.GeoDataFrame({"tipo": tipos}, geometry=vias, crs=3763)
    ruas["geometry"] = ruas.intersection(concelho)
    ruas = ruas[~ruas.geometry.is_empty & (ruas.geometry.length > 0) & ~ruas["tipo"].isin(g.ESTRADAS_EXCLUIDAS)].reset_index(drop=True)
    classes = [[], [], []]       # polilinhas por classe: 0 quase nenhuma, 1 alguma, 2 boa
    comp = np.zeros(3)
    sem_dados = 0
    for geom in ruas.geometry:
        for p in (geom.geoms if hasattr(geom, "geoms") else [geom]):
            if p.geom_type != "LineString" or p.length < 1:
                continue
            ds = np.arange(0, p.length, 10.0)
            ds = np.append(ds, p.length) if ds[-1] < p.length - 0.5 else ds
            pts = [p.interpolate(dd) for dd in ds]
            vals = []
            for pt in pts:
                c, r = int((pt.x - x0) // PX), int((y0 + ny * PX - pt.y) // PX)
                w = copa[max(r - JANELA_RUA, 0):r + JANELA_RUA + 1, max(c - JANELA_RUA, 0):c + JANELA_RUA + 1]
                w = w[~np.isnan(w)] if w.size else w
                vals.append(100 * float(w.mean()) if w.size else np.nan)
            seg_cls = []
            for a, b in zip(vals[:-1], vals[1:]):
                v = np.nanmean([a, b]) if not (np.isnan(a) and np.isnan(b)) else np.nan
                seg_cls.append(None if np.isnan(v) else (0 if v < CLASSES_COPA[0] else 1 if v < CLASSES_COPA[1] else 2))
            ini = 0
            while ini < len(seg_cls):
                c = seg_cls[ini]
                fim = ini
                while fim + 1 < len(seg_cls) and seg_cls[fim + 1] == c:
                    fim += 1
                trecho = pts[ini:fim + 2]
                comprimento = sum(trecho[i].distance(trecho[i + 1]) for i in range(len(trecho) - 1))
                if c is None:
                    sem_dados += comprimento
                else:
                    classes[c].append(np.round(np.array([[q.x - x0, q.y - y0] for q in trecho])).astype(int).ravel().tolist())
                    comp[c] += comprimento
                ini = fim + 1
    tot = comp.sum()
    extras["copa"] = {
        "por_freguesia": cop_f, "px": PX, "janela_m": (2 * JANELA_RUA + 1) * PX, "limites": list(CLASSES_COPA),
        "cidade_pct": round(100 * float(va.mean()), 1), "cobertura_dados_pct": round(100 * len(va) / mk_all.sum(), 1),
        "ruas_km": [round(float(c) / 1000, 1) for c in comp], "ruas_pct": [round(100 * float(c) / tot, 1) for c in comp],
        "ruas_sem_dados_km": round(sem_dados / 1000, 1), "ruas": classes,
    }
    print("copa do concelho:", extras["copa"]["cidade_pct"], "% · ruas km por classe:", extras["copa"]["ruas_km"], "· sem dados km:", extras["copa"]["ruas_sem_dados_km"])
    print("equipamentos:", extras["equipamentos"]["total"], extras["equipamentos"]["por_tipo"], "sem árvore:", extras["equipamentos"]["sem_arvore"], "copa mediana 50 m:", extras["equipamentos"]["copa_mediana_50"])
    print("casos de árvores no concelho:", len(extras["casos"]))
    SAIDA.mkdir(exist_ok=True)
    (SAIDA / "extras.json").write_text(json.dumps(extras, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"gravado {SAIDA / 'extras.json'} ({(SAIDA / 'extras.json').stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
