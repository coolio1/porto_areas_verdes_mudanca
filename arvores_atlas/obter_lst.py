"""Atlas das árvores · temperatura de superfície de verão (Landsat 8/9, via Google Earth Engine).

Só raster (mediana de verões 2019-2025, Jun-Set, CLOUD_COVER < 30, máscara de nuvem/sombra); nenhuma geometria sai do GEE.
Escreve `arvores_atlas/dados/lst_verao.tif` (EPSG:3763, 30 m): banda 1 = °C (mediana), banda 2 = nº de cenas válidas.
Correr com o Python do sistema (tem `ee`; o venv não):  python arvores_atlas/obter_lst.py
Precisa de GEE_PROJECT no .env global e de `earthengine authenticate` feito.
"""
import json
import os
import urllib.request
from pathlib import Path

import ee
from dotenv import load_dotenv

AQUI = Path(__file__).resolve().parent
load_dotenv(AQUI.parents[1] / ".env")
ee.Initialize(project=os.environ["GEE_PROJECT"])
o = json.loads((AQUI / "saida" / "dados.json").read_text(encoding="utf-8"))["origem"]
x0, y0, w, h = o["x0"], o["y0"], o["largura"], o["altura"]      # y0 = limite sul
reg = ee.Geometry.Rectangle([x0, y0, x0 + w, y0 + h], proj="EPSG:3763", geodesic=False)


def prep(i):
    ok = i.select("QA_PIXEL").bitwiseAnd(0b11111).eq(0)          # sem fill, dilatada, cirrus, nuvem, sombra
    st = i.select("ST_B10").multiply(0.00341802).add(149.0).subtract(273.15)
    return st.updateMask(ok).rename("lst")


cols = [ee.ImageCollection(c).filterBounds(reg).filter(ee.Filter.calendarRange(6, 9, "month"))
        .filter(ee.Filter.calendarRange(2019, 2025, "year")).filter(ee.Filter.lt("CLOUD_COVER", 30)).map(prep)
        for c in ("LANDSAT/LC08/C02/T1_L2", "LANDSAT/LC09/C02/T1_L2")]
col = cols[0].merge(cols[1])
print("cenas:", col.size().getInfo())
img = col.median().addBands(col.count().rename("n"))
url = img.getDownloadURL({"region": reg, "crs": "EPSG:3763", "scale": 30, "format": "GEO_TIFF"})
with urllib.request.urlopen(url, timeout=300) as r:
    assert r.status == 200, r.status
    dados = r.read()
(AQUI / "dados" / "lst_verao.tif").write_bytes(dados)
print("gravado", len(dados), "bytes")
