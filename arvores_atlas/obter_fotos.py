"""Atlas das árvores · uma foto de rua (Mapillary, CC BY-SA 4.0) por árvore classificada, quando há uma a apontar para ela.

Escolha (uma só por árvore; 1.ª camada estrita, 2.ª mais larga e marcada `aprox`): imagem não panorâmica, a 8-25 m da árvore, com o rumo da câmara a ≤ 15° da direcção da árvore;
pontua por distância perto de 14 m, pouco desvio e data recente. Guarda a miniatura (640 px) em `arvores/fotos/<id>.jpg` e a lista
`saida/fotos.json` (índice da árvore em `dados.json["classificadas"]` → id, autor, data). MAPILLARY_TOKEN no .env global.
Correr com o Python do sistema (precisa de Pillow e pyproj):  python -X utf8 arvores_atlas/obter_fotos.py
"""
import io
import json
import math
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv
from PIL import Image
from pyproj import Transformer

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
load_dotenv(RAIZ.parent / ".env")
TOK = os.environ["MAPILLARY_TOKEN"]
DESTINO = RAIZ / "arvores" / "fotos"
DESTINO.mkdir(parents=True, exist_ok=True)
tr = Transformer.from_crs(3763, 4326, always_xy=True)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "porto-verde-atlas/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        assert r.status == 200, r.status
        return r.read()


def candidatas(lon, lat, d=0.0003):
    bbox = f"{lon-d:.6f},{lat-d:.6f},{lon+d:.6f},{lat+d:.6f}"
    q = urllib.parse.urlencode({"bbox": bbox, "limit": 80, "access_token": TOK,
                                "fields": "id,captured_at,computed_compass_angle,computed_geometry,is_pano,creator,thumb_1024_url"})
    return json.loads(get("https://graph.mapillary.com/images?" + q))["data"]


def rumo(la1, lo1, la2, lo2):
    f1, f2, dl = map(math.radians, (la1, la2, lo2 - lo1))
    return (math.degrees(math.atan2(math.sin(dl) * math.cos(f2), math.cos(f1) * math.sin(f2) - math.sin(f1) * math.cos(f2) * math.cos(dl))) + 360) % 360


def dist(la1, lo1, la2, lo2):
    return math.hypot((la2 - la1) * 111320, (lo2 - lo1) * 111320 * math.cos(math.radians(la1)))


def melhor(lon, lat, dmin=8, dmax=25, dmaxang=15):
    best, pts = None, -1e9
    for m in candidatas(lon, lat):
        if m.get("is_pano") or not m.get("computed_geometry") or m.get("computed_compass_angle") is None or not m.get("thumb_1024_url"):
            continue
        lo, la = m["computed_geometry"]["coordinates"]
        dd = dist(lat, lon, la, lo)
        dif = abs((rumo(la, lo, lat, lon) - m["computed_compass_angle"] + 180) % 360 - 180)
        if dd < dmin or dd > dmax or dif > dmaxang:
            continue
        p = -abs(dd - 14) - dif / 2 + m.get("captured_at", 0) / 1e11     # recente ganha um pouco
        if p > pts:
            best, pts = m, p
    return best


def main():
    d = json.loads((AQUI / "saida" / "dados.json").read_text(encoding="utf-8"))
    x0, y0 = d["origem"]["x0"], d["origem"]["y0"]
    saida, n_novas = {}, 0
    for i, k in enumerate(d["classificadas"]):
        lon, lat = tr.transform(k["x"] + x0, k["y"] + y0)
        m, aprox = melhor(lon, lat), False
        if not m:
            m, aprox = melhor(lon, lat, 4, 30, 30), True      # 2.ª camada: mais perto/larga, marcada como aproximada
        if not m:
            continue
        f = DESTINO / f'{m["id"]}.jpg'
        if not f.exists():
            im = Image.open(io.BytesIO(get(m["thumb_1024_url"]))).convert("RGB")
            im.thumbnail((640, 640))
            im.save(f, "JPEG", quality=76, optimize=True)
            n_novas += 1
        saida[str(i)] = {"id": m["id"], "autor": m.get("creator", {}).get("username", ""),
                         "data": time.strftime("%Y-%m-%d", time.gmtime(m["captured_at"] / 1000)), "aprox": aprox}
        time.sleep(0.1)
    (AQUI / "saida" / "fotos.json").write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tot = sum(p.stat().st_size for p in DESTINO.glob("*.jpg"))
    print(f"árvores com foto: {len(saida)} de {len(d['classificadas'])}; ficheiros: {len(list(DESTINO.glob('*.jpg')))} ({tot / 1e6:.1f} MB); novos: {n_novas}")


if __name__ == "__main__":
    main()
