"""Atlas das árvores · análise «Calor»: temperatura de superfície de verão × copa LiDAR, em células de 90 m.

Escreve `arvores_atlas/saida/calor.json` (o `gerar_arvores.py` junta-o aos dados). Precisa de `dados/lst_verao.tif`
(`obter_lst.py`, Python do sistema) e de `S:\\3 30 300\\dados\\copa`. Correr com o venv:  python arvores_atlas/gerar_calor.py
Método: copa (mosaico de `gerar_extras.mosaico_copa`, 2 m) repartida em «pública» (parques de `acessibilidade/parques_porto.geojson` +
ruas OSM com 7 m para cada lado) e «fora de parques e ruas» (quintais, logradouros, recintos e outros terrenos); média por célula de 90 m
(3 × 3 pixels de 30 m do Landsat); só células com ≥ 95 % dentro do concelho e ≥ 5 cenas válidas. Associação estatística, não causalidade.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio import features
from rasterio.transform import from_origin
from shapely.geometry import LineString

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_dados as g
import gerar_extras as ge

K = 3                 # pixels de 30 m por lado da célula (90 m)
RAIO_RUA = 7          # m de cada lado do eixo
CLASSES = [(0, 10), (10, 20), (20, 35), (35, 101)]   # % de copa total da célula


def main():
    d = json.loads((g.SAIDA / "dados.json").read_text(encoding="utf-8"))
    o = d["origem"]
    x0, y0 = o["x0"], o["y0"]
    copa, edif = ge.mosaico_copa(x0, y0, x0 + o["largura"], y0 + o["altura"])
    ny, nx = copa.shape
    PX = ge.PX
    top = y0 + ny * PX
    tf = from_origin(x0, top, PX, PX)
    fr = gpd.read_file(g.CAOP, layer="cont_freguesias", where="dtmnfr LIKE '1312%'").to_crs(3763)
    conc = fr.union_all()
    parques = gpd.read_file(g.RAIZ / "acessibilidade" / "parques_porto.geojson").to_crs(3763).union_all()
    tr = Transformer.from_crs(4326, 3763, always_xy=True)
    vias = []
    for e in json.loads((g.DADOS / "ruas.json").read_text(encoding="utf-8"))["elements"]:
        gg = e.get("geometry")
        if e.get("type") != "way" or not gg or len(gg) < 2 or e["tags"]["highway"] in g.ESTRADAS_EXCLUIDAS:
            continue
        xs, ys = tr.transform([p["lon"] for p in gg], [p["lat"] for p in gg])
        vias.append(LineString(zip(xs, ys)))
    ruas = gpd.GeoSeries(vias, crs=3763).buffer(RAIO_RUA).union_all()

    def ras(geom):
        return features.rasterize([(geom, 1)], out_shape=copa.shape, transform=tf, fill=0, dtype="uint8").astype(bool)

    publico, dentro = ras(parques) | ras(ruas), ras(conc)
    valido = ~np.isnan(copa) & dentro
    cp = np.nan_to_num(copa)
    ed = np.nan_to_num(edif)

    with rasterio.open(g.DADOS / "lst_verao.tif") as s:
        lst, nc, b = s.read(1).astype(float), s.read(2), s.bounds
    f = int(round(30 / PX)) if False else 15          # pixels de 2 m por pixel de 30 m
    nr, ncol = lst.shape
    # índice do canto superior esquerdo de cada pixel de 30 m no mosaico de 2 m
    ii = np.rint((top - (b.top - 30 * np.arange(nr))) / PX).astype(int)
    jj = np.rint(((b.left + 30 * np.arange(ncol)) - x0) / PX).astype(int)

    def agrega(a):
        out = np.full((nr, ncol), np.nan)
        for r, i in enumerate(ii):
            if i < 0 or i + f > ny:
                continue
            fatia = a[i:i + f]
            for c, j in enumerate(jj):
                if j < 0 or j + f > nx:
                    continue
                out[r, c] = fatia[:, j:j + f].mean()
        return out

    A = {"v": agrega(valido.astype(float)), "pub": agrega(cp * (publico & valido)), "priv": agrega(cp * (~publico & valido)),
         "ed": agrega(ed * valido)}
    lst[lst <= 0] = np.nan

    def bloco(a):
        h, w = (a.shape[0] // K) * K, (a.shape[1] // K) * K
        return np.nanmean(a[:h, :w].reshape(h // K, K, w // K, K), axis=(1, 3))

    L, N = bloco(lst), bloco(nc.astype(float))
    V, P, R, E = (bloco(A[k]) for k in ("v", "pub", "priv", "ed"))
    T = P + R
    ok = (V > 0.95) & (N >= 5) & np.isfinite(L) & np.isfinite(T)
    y = L[ok]
    res = {"celula": 90 * 1, "n_celulas": int(ok.sum()), "lst_mediana": round(float(np.median(y)), 1),
           "lst_p5": round(float(np.percentile(y, 5)), 1), "lst_p95": round(float(np.percentile(y, 95)), 1)}
    res["classes"] = []
    for lo, hi in CLASSES:
        m = ok & (T * 100 >= lo) & (T * 100 < hi)
        res["classes"].append({"de": lo, "ate": min(hi, 100), "n": int(m.sum()), "lst": round(float(np.median(L[m])), 1)})
    X = np.c_[np.ones(ok.sum()), P[ok] * 100, R[ok] * 100, E[ok] * 100]
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    res["coef_10pp"] = {"publica": round(float(beta[1]) * 10, 2), "privada": round(float(beta[2]) * 10, 2), "edificado": round(float(beta[3]) * 10, 2)}
    res["r2"] = round(float(1 - ((y - X @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()), 2)
    ed_baixo = ok & (E < 0.25)
    pobre, rica = ed_baixo & (R < 0.10), ed_baixo & (R >= 0.25)
    res["estrato"] = {"n_pouca": int(pobre.sum()), "n_muita": int(rica.sum()), "lst_pouca": round(float(np.median(L[pobre])), 1),
                      "lst_muita": round(float(np.median(L[rica])), 1)}
    tot = cp[valido].mean()
    res["copa_publica_pct"] = round(100 * float((cp * (publico & valido))[valido].mean()), 1)
    res["copa_privada_pct"] = round(100 * float((cp * (~publico & valido))[valido].mean()), 1)
    res["copa_total_pct"] = round(100 * float(tot), 1)
    # grelha para o mapa (de baixo para cima; coordenadas do atlas = metros a partir de x0, y0)
    cel = 30 * K
    nrb, ncb = L.shape
    oy = (b.top - nrb * cel) - y0
    ox = b.left - x0
    def lin(a, esc, tipo=int):
        a = a[::-1]
        return [int(round(v * esc)) if np.isfinite(v) and ok[::-1].ravel()[k] else -1 for k, v in enumerate(a.ravel())]
    res["grelha"] = {"ox": round(ox, 1), "oy": round(oy, 1), "cel": cel, "nc": ncb, "nr": nrb,
                     "lst": lin(L, 10), "pub": lin(P, 100), "priv": lin(R, 100), "edif": lin(E, 100)}
    (g.SAIDA / "calor.json").write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print({k: v for k, v in res.items() if k != "grelha"})


if __name__ == "__main__":
    main()
