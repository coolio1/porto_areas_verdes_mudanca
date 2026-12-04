"""Atlas das árvores · ruas que o Plano de Arborização (CMP, 2025) nomeia como prioritárias, com a copa e o calor de hoje.

Fonte dos nomes (texto do Plano, nunca a figura 68): p. 117 («prioridade de intervenção às ruas não arborizadas nas zonas mais centrais»:
Constituição, Serpa Pinto, Camões, João Pedro Ribeiro, Santa Catarina, Alegria, Santos Pousada, Vale Formoso, Antero de Quental; e as que ligam
aos concelhos vizinhos: Monte dos Burgos, Amial) e cap. 6 (as 10 ruas-protótipo: Heroísmo, Camões, Duque de Saldanha, Constituição, Serpa Pinto,
Cinco de Outubro, Rodrigues de Freitas, Pinto Bessa, Gondarém, Damião de Góis). A geometria é a do OpenStreetMap (`dados/ruas.json`), por nome exacto;
o Plano indica «troços» que não delimita aqui, por isso a rua inteira (dentro do concelho) é medida por segmentos de 10 m.
Escreve `saida/plano.json`. Venv:  python arvores_atlas/gerar_plano.py   (precisa de `dados/lst_verao.tif` e da copa em S:\\)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_dados as g
import gerar_extras as ge

# nome mostrado → (nomes OSM exactos, normalizados; origem no Plano)
RUAS = {
    "Rua da Constituição": (["rua da constituicao"], "p. 117 e protótipo"),
    "Rua de Serpa Pinto": (["rua de serpa pinto"], "p. 117 e protótipo"),
    "Rua de Camões": (["rua de camoes"], "p. 117 e protótipo"),
    "Rua de João Pedro Ribeiro": (["rua de joao pedro ribeiro"], "p. 117"),
    "Rua de Santa Catarina": (["rua de santa catarina"], "p. 117"),
    "Rua da Alegria": (["rua da alegria"], "p. 117"),
    "Rua de Santos Pousada": (["rua de santos pousada", "rua santos pousada"], "p. 117"),
    "Rua de Vale Formoso": (["rua de vale formoso"], "p. 117"),
    "Rua de Antero de Quental": (["rua de antero de quental", "rua antero de quental"], "p. 117"),
    "Rua do Monte dos Burgos": (["rua do monte dos burgos"], "p. 117 (liga aos concelhos vizinhos)"),
    "Rua do Amial": (["rua do amial"], "p. 117 (liga aos concelhos vizinhos)"),
    "Rua do Heroísmo": (["rua do heroismo"], "protótipo"),
    "Rua do Duque de Saldanha": (["rua do duque da saldanha"], "protótipo; no OpenStreetMap chama-se «Duque da Saldanha»"),
    "Rua de Cinco de Outubro": (["rua de cinco de outubro"], "protótipo"),
    "Avenida de Rodrigues de Freitas": (["avenida de rodrigues de freitas"], "protótipo"),
    "Rua de Pinto Bessa": (["rua de pinto bessa"], "protótipo"),
    "Rua de Gondarém": (["rua de gondarem"], "protótipo"),
    "Rua de Damião de Góis": (["rua de damiao de gois", "rua damiao de gois"], "protótipo"),
}


def norm(s):
    return re.sub(r"[^a-z0-9 ]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode()).strip()


def main():
    d = json.loads((g.SAIDA / "dados.json").read_text(encoding="utf-8"))
    o = d["origem"]
    x0, y0 = o["x0"], o["y0"]
    copa, _ = ge.mosaico_copa(x0, y0, x0 + o["largura"], y0 + o["altura"])
    ny, nx = copa.shape
    PX = ge.PX
    fr = gpd.read_file(g.CAOP, layer="cont_freguesias", where="dtmnfr LIKE '1312%'").to_crs(3763)
    conc = fr.union_all()
    tr = Transformer.from_crs(4326, 3763, always_xy=True)
    por_nome = {}
    for e in json.loads((g.DADOS / "ruas.json").read_text(encoding="utf-8"))["elements"]:
        gg, nome = e.get("geometry"), e.get("tags", {}).get("name")
        if e.get("type") != "way" or not gg or len(gg) < 2 or not nome:
            continue
        xs, ys = tr.transform([p["lon"] for p in gg], [p["lat"] for p in gg])
        por_nome.setdefault(norm(nome), []).append(LineString(zip(xs, ys)))
    s = rasterio.open(g.DADOS / "lst_verao.tif")
    lst = s.read(1)
    b = s.bounds
    saida = []
    for rotulo, (nomes, origem) in RUAS.items():
        linhas = [l.intersection(conc) for n in nomes for l in por_nome.get(n, [])]
        segs, cop, quentes, comp_t, comp_baixa = [], [], [], 0.0, 0.0
        for geom in linhas:
            for p in (geom.geoms if hasattr(geom, "geoms") else [geom]):
                if p.geom_type != "LineString" or p.length < 1:
                    continue
                segs.append([round(v) for xy in p.coords for v in (xy[0] - x0, xy[1] - y0)])
                ds = np.arange(0, p.length, 10.0)
                for dd in ds:
                    pt = p.interpolate(dd)
                    c, r = int((pt.x - x0) // PX), int((y0 + ny * PX - pt.y) // PX)
                    w = copa[max(r - ge.JANELA_RUA, 0):r + ge.JANELA_RUA + 1, max(c - ge.JANELA_RUA, 0):c + ge.JANELA_RUA + 1]
                    w = w[~np.isnan(w)] if w.size else w
                    if w.size:
                        v = 100 * float(w.mean())
                        cop.append(v)
                        comp_t += 10
                        comp_baixa += 10 if v < ge.CLASSES_COPA[0] else 0
                    ci, ri = int((pt.x - b.left) // 30), int((b.top - pt.y) // 30)
                    if 0 <= ri < lst.shape[0] and 0 <= ci < lst.shape[1] and lst[ri, ci] > 0:
                        quentes.append(float(lst[ri, ci]))
        if not cop:
            print("sem dados:", rotulo)
            continue
        saida.append({"rua": rotulo, "origem": origem, "km": round(comp_t / 1000, 2), "copa_pct": round(float(np.mean(cop)), 1),
                      "sem_copa_pct": round(100 * comp_baixa / comp_t, 0), "lst": round(float(np.median(quentes)), 1) if quentes else None,
                      "linhas": segs})
    (g.SAIDA / "plano.json").write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for r in sorted(saida, key=lambda r: (r["copa_pct"], -(r["lst"] or 0))):
        print(f'{r["rua"]:34} {r["km"]:5} km  copa {r["copa_pct"]:5}%  <10%: {r["sem_copa_pct"]:3.0f}%  {r["lst"]} °C  [{r["origem"]}]')


if __name__ == "__main__":
    main()
