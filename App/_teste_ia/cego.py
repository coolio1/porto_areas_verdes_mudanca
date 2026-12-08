"""Protocolo cego: 20 fotos x 3 modelos (OpenRouter). Grava resultados/cego/<foto>_<letra>.png (letra aleatória por foto) e chave.json;
gera resultados/cego/index.html para avaliação sem saber o modelo. Uso: python -X utf8 cego.py (corre a partir de _teste_ia)."""
import base64, json, os, random, urllib.parse, urllib.request
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
TOK, KEY = os.environ["MAPILLARY_TOKEN"], os.environ["OPENROUTER_API_KEY"]
AQUI = Path(__file__).parent
FOTOS, SAIDA = AQUI / "fotos_teste", AQUI / "resultados" / "cego"
SAIDA.mkdir(parents=True, exist_ok=True)
MODELOS = ["google/gemini-3.1-flash-image", "google/gemini-2.5-flash-image", "google/gemini-3.1-flash-lite-image"]
EXTRA = {"clerigos": (-8.6146, 41.1458), "sao-bento": (-8.6105, 41.1455), "campo24": (-8.5985, 41.1485),
         "marques": (-8.6010, 41.1620), "bolhao": (-8.6070, 41.1500), "trindade": (-8.6090, 41.1525),
         "ramalde": (-8.6450, 41.1700), "paranhos": (-8.6020, 41.1770), "lordelo": (-8.6580, 41.1520),
         "campanha": (-8.5860, 41.1480), "pasteleira": (-8.6700, 41.1480), "asprela": (-8.6000, 41.1790)}
INSTR = "Plant street trees along the sidewalk, add a bench, and make the sidewalk look wider if it is narrow."


def get(url, **kw):
    with urllib.request.urlopen(urllib.request.Request(url, **kw), timeout=240) as r:
        assert r.status == 200, r.status
        return r.read()


meta = {m["ficheiro"]: m for m in json.loads((FOTOS / "meta.json").read_text(encoding="utf-8"))}
for nome, (lon, lat) in EXTRA.items():
    f = FOTOS / f"{nome}.jpg"
    if f.exists() or len(list(FOTOS.glob("*.jpg"))) >= 20:
        continue
    d = 0.0008
    q = urllib.parse.urlencode({"bbox": f"{lon-d:.6f},{lat-d:.6f},{lon+d:.6f},{lat+d:.6f}", "limit": 60, "access_token": TOK,
                                "fields": "id,captured_at,is_pano,creator,thumb_1024_url"})
    ok = [m for m in json.loads(get("https://graph.mapillary.com/images?" + q))["data"] if not m.get("is_pano") and m.get("thumb_1024_url")]
    if not ok:
        print(nome, "sem imagem"); continue
    m = max(ok, key=lambda m: m["captured_at"])
    f.write_bytes(get(m["thumb_1024_url"]))
    meta[f.name] = {"ficheiro": f.name, "id": m["id"], "captured_at": m["captured_at"], "autor": (m.get("creator") or {}).get("username")}
(FOTOS / "meta.json").write_text(json.dumps(list(meta.values()), ensure_ascii=False, indent=1), encoding="utf-8")

fotos = sorted(FOTOS.glob("*.jpg"))[:20]
chave_f = SAIDA / "chave.json"
chave = json.loads(chave_f.read_text(encoding="utf-8")) if chave_f.exists() else {}
custo = 0.0
for foto in fotos:
    ordem = chave.setdefault(foto.stem, dict(zip("ABC", random.sample(MODELOS, 3))))
    b64 = base64.b64encode(foto.read_bytes()).decode()
    for letra, modelo in ordem.items():
        out = SAIDA / f"{foto.stem}_{letra}.png"
        if out.exists():
            continue
        corpo = {"model": modelo, "modalities": ["image", "text"], "messages": [{"role": "user", "content": [
            {"type": "text", "text": "Edit this real street photo. Keep the buildings, camera angle, lighting and every existing element exactly as they are; "
             "change only what is asked. Photorealistic, no text, no people added. Request: " + INSTR},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}]}
        try:
            d = json.loads(get("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(corpo).encode(),
                               headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"}))
            imgs = d["choices"][0]["message"].get("images") or []
            if imgs:
                out.write_bytes(base64.b64decode(imgs[0]["image_url"]["url"].split(",", 1)[1]))
            custo += (d.get("usage") or {}).get("cost", 0) or 0
            print(foto.stem, letra, "ok" if imgs else "sem imagem", flush=True)
        except Exception as e:
            print(foto.stem, letra, "ERRO", repr(e)[:120], flush=True)
chave_f.write_text(json.dumps(chave, indent=1), encoding="utf-8")
h = ["<meta charset=utf-8><title>Teste cego</title><body style='font:14px sans-serif'><p>Para cada foto, escolhe a melhor letra (sem saber o modelo). Instrução: " + INSTR + "</p>"]
for foto in fotos:
    h.append(f"<h3>{foto.stem}</h3><div style='display:flex;gap:6px'><figure><img src='../../fotos_teste/{foto.name}' width=380><figcaption>original</figcaption></figure>")
    for l in "ABC":
        h.append(f"<figure><img src='{foto.stem}_{l}.png' width=380><figcaption>{l}</figcaption></figure>")
    h.append("</div>")
(SAIDA / "index.html").write_text("".join(h), encoding="utf-8")
print("custo (usage.cost):", round(custo, 3))
