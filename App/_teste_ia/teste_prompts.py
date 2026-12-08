"""Teste cego de prompts de redesenho: 5 fotos x 4 versões (V2, V3, V3 com passo A, V3 no MAI) no NB2.
Grava resultados/prompts/<foto>_<letra>.png, chave.json e index.html. Retoma onde ficou. Uso: python -X utf8 teste_prompts.py (a partir de _teste_ia)."""
import base64, json, os, random, urllib.request
from pathlib import Path
from dotenv import load_dotenv
import prompts_tipos as P

load_dotenv(Path(r"C:\Users\quent\OneDrive\Claude\.env"))
KEY = os.environ["OPENROUTER_API_KEY"]
AQUI = Path(__file__).parent
SAIDA = AQUI / "resultados" / "prompts5"; SAIDA.mkdir(parents=True, exist_ok=True)
NB2, TEXTO = "google/gemini-3.1-flash-image", "google/gemini-3.1-flash-lite"
MAI = "microsoft/mai-image-2.6-20260904"  # Flash não confirmado no OpenRouter; se 404, confirmar o slug
V3 = P.TIPOS
TIPOS = list(V3)
EXCLUIR = {"antas"}  # já tem plátanos: má foto para árvores
PASSO_A = ("You see a real, blurred street photo in Porto. Task type: {t}. Level: ambitious. Describe the scene (street width, lanes, parking side, existing trees, roofs/canopies) "
           "and write ONE bold, concrete image-edit instruction in English for an image model, that fits this exact scene and does not invent geometry (if it cannot fit, propose the closest feasible change). "
           "Rules: new trees only under open sky; no new people except explicitly requested; no logos; only text allowed is the word BUS. "
           'Answer JSON only: {{"cabe": true|false, "motivo": "...", "prompt_en": "..."}}')


def chamar(corpo):
    req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(corpo).encode(),
                                 headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        assert r.status == 200, r.status
        return json.loads(r.read())


def img_msg(texto, b64):
    return [{"role": "user", "content": [{"type": "text", "text": texto}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}]


fotos = [f for f in sorted((AQUI / "fotos_teste").glob("*.jpg")) if f.stem not in EXCLUIR][:5]
atrib = {f.stem: TIPOS[i % 6] for i, f in enumerate(fotos)}
cf = SAIDA / "chave.json"
chave = json.loads(cf.read_text(encoding="utf-8")) if cf.exists() else {}
custo = 0.0
for f in fotos:
    t = atrib[f.stem]; b64 = base64.b64encode(f.read_bytes()).decode()
    ordem = chave.setdefault(f.stem, {"tipo": t, "letras": dict(zip("ABCD", random.sample(["V2", "V3", "V3A", "MAI"], 4)))})
    pa = SAIDA / f"{f.stem}_passoA.json"
    for letra, v in ordem["letras"].items():
        out = SAIDA / f"{f.stem}_{letra}.png"
        if out.exists():
            continue
        try:
            modelo = MAI if v == "MAI" else NB2
            if v in ("V3", "MAI"):
                texto = P.BASE + V3[t] + P.COMUM
            elif v == "V2":
                texto = P.BASE + P.TIPOS_V2[t] + P.COMUM
            else:
                if not pa.exists():
                    d = chamar({"model": TEXTO, "messages": img_msg(PASSO_A.format(t=t), b64)})
                    custo += (d.get("usage") or {}).get("cost", 0) or 0
                    pa.write_text(d["choices"][0]["message"]["content"], encoding="utf-8")
                raw = pa.read_text(encoding="utf-8").strip().strip("`").removeprefix("json").strip()
                texto = P.BASE + json.loads(raw)["prompt_en"] + P.COMUM
            d = chamar({"model": modelo, "modalities": ["image", "text"], "messages": img_msg(texto, b64)})
            custo += (d.get("usage") or {}).get("cost", 0) or 0
            imgs = d["choices"][0]["message"].get("images") or []
            if imgs:
                out.write_bytes(base64.b64decode(imgs[0]["image_url"]["url"].split(",", 1)[1]))
            print(f.stem, letra, "ok" if imgs else "sem imagem", flush=True)
        except Exception as e:
            print(f.stem, letra, "ERRO", repr(e)[:120], flush=True)
    cf.write_text(json.dumps(chave, ensure_ascii=False, indent=1), encoding="utf-8")
    if custo > 5:
        print("TECTO 5 USD ATINGIDO"); break
linhas = "".join(
    f'<h3>{f.stem} · {atrib[f.stem]}</h3><div style="display:flex;gap:8px"><figure><img src="../../fotos_teste/{f.name}" width="320"><figcaption>ORIGINAL</figcaption></figure>'
    + "".join(f'<figure><img src="{f.stem}_{l}.png" width="320"><figcaption>{l}</figcaption></figure>' for l in "ABCD" if (SAIDA / f"{f.stem}_{l}.png").exists()) + "</div>"
    for f in fotos)
(SAIDA / "index.html").write_text(f'<meta charset="utf-8"><body style="font:14px sans-serif">{linhas}', encoding="utf-8")
print("custo", round(custo, 3))
