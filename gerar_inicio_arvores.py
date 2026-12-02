"""Gera o mapa de fundo da entrada para a área «Árvores» e os números dela.

Saídas: assets/images/inicio/mapa-arvores.png (as árvores do inventário da Câmara sobre a base de
`mapa-base.png`, mesmo enquadramento de `gerar_inicio_mapas.py`) e _data/inicio_arvores.json
(total, total_txt com espaço duro, espécies, classificadas: a entrada lê as contagens daqui, nunca escritas à mão).
Entrada: arvores_atlas/saida/dados.json (gerado por `arvores_atlas/gerar_dados.py`; gitignored).

Uso (venv do projecto, tem pyproj e pillow):  python gerar_inicio_arvores.py
"""
import json
import os
from pathlib import Path

from PIL import Image, ImageDraw
from pyproj import Transformer

RAIZ = Path(__file__).resolve().parent
W, H = 1400, 700
LON0, LON1, LAT0, LAT1 = -8.70, -8.54, 41.13, 41.19      # igual a gerar_inicio_mapas.py
X0, X1, Y0, Y1 = 63, 1300, 36, 596
LARGURA = 900
S = 4                                                       # sobreamostragem
COR = (0x3E, 0x94, 0x67)


def main():
    d = json.loads((RAIZ / "arvores_atlas" / "saida" / "dados.json").read_text(encoding="utf-8"))
    o, a = d["origem"], d["arvores"]
    t = Transformer.from_crs("EPSG:3763", "EPSG:4326", always_xy=True)
    lon, lat = t.transform([o["x0"] + x for x in a["x"]], [o["y0"] + y for y in a["y"]])
    base = Image.open(RAIZ / "assets" / "images" / "inicio" / "mapa-base.png").convert("RGB")
    esc = LARGURA / (X1 - X0)
    im = base.resize((base.width * S // 2, base.height * S // 2), Image.LANCZOS)
    dr = ImageDraw.Draw(im)
    f = S / 2
    r = 0.9 * f
    for lo, la in zip(lon, lat):
        x = ((lo - LON0) / (LON1 - LON0) * W - X0) * esc * f
        y = ((LAT1 - la) / (LAT1 - LAT0) * H - Y0) * esc * f
        dr.ellipse((x - r, y - r, x + r, y + r), fill=COR)
    im = im.resize(base.size, Image.LANCZOS).convert("P", palette=Image.ADAPTIVE, colors=48)
    destino = Path(os.environ.get("PV_SAIDA", RAIZ / "assets" / "images" / "inicio")) / "mapa-arvores.png"   # PV_SAIDA=<scratchpad> se a gravação directa falhar, e depois cp
    im.save(destino, optimize=True)
    print(f"{destino.name}: {im.size}, {destino.stat().st_size // 1024} KB")
    json_dest = (Path(os.environ["PV_SAIDA"]) if "PV_SAIDA" in os.environ else RAIZ / "_data") / "inicio_arvores.json"
    n = {"total": d["total"], "total_txt": f'{d["total"]:,}'.replace(",", " "), "especies": len(d["especies"]), "classificadas": len(d["classificadas"])}
    json_dest.write_text(json.dumps(n, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(n)


if __name__ == "__main__":
    main()
