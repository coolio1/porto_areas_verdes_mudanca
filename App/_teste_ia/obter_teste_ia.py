"""Descarrega fotos de rua do Porto (Mapillary, CC BY-SA 4.0) para o teste dos modelos de IA de redesenho. Uso: python -X utf8 obter_teste_ia.py <pasta_saida>"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
TOK = os.environ["MAPILLARY_TOKEN"]
SAIDA = Path(sys.argv[1])
SAIDA.mkdir(parents=True, exist_ok=True)

PONTOS = {
    "santa-catarina": (-8.6066, 41.1494),
    "aliados": (-8.6110, 41.1480),
    "cedofeita": (-8.6180, 41.1545),
    "boavista": (-8.6350, 41.1580),
    "constituicao": (-8.6060, 41.1630),
    "bonjardim": (-8.6082, 41.1495),
    "antas": (-8.5930, 41.1650),
    "foz": (-8.6770, 41.1520),
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "porto-verde-teste/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        assert r.status == 200, r.status
        return r.read()


meta = []
d = 0.0008
for nome, (lon, lat) in PONTOS.items():
    bbox = f"{lon-d:.6f},{lat-d:.6f},{lon+d:.6f},{lat+d:.6f}"
    q = urllib.parse.urlencode({"bbox": bbox, "limit": 60, "access_token": TOK,
                                "fields": "id,captured_at,is_pano,creator,thumb_1024_url"})
    dados = json.loads(get("https://graph.mapillary.com/images?" + q))["data"]
    ok = [m for m in dados if not m.get("is_pano") and m.get("thumb_1024_url")]
    ok.sort(key=lambda m: m["captured_at"], reverse=True)
    if not ok:
        print(nome, "sem imagem")
        continue
    m = ok[0]
    (SAIDA / f"{nome}.jpg").write_bytes(get(m["thumb_1024_url"]))
    meta.append({"ficheiro": f"{nome}.jpg", "id": m["id"], "captured_at": m["captured_at"],
                 "autor": (m.get("creator") or {}).get("username")})
    print(nome, "ok", m["id"])
(SAIDA / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
