"""MAI-Image-2.7-Flash (Azure Foundry, edição multipart) nas mesmas 5 fotos do teste cego de prompts, com o prompt V3.
Grava na letra que o chave.json atribuiu ao MAI e volta a gerar o index (via teste_prompts, que salta o que já existe).
Uso: python -X utf8 teste_mai.py (a partir de _teste_ia). Precisa de AZURE_MAI_ENDPOINT, AZURE_MAI_KEY, AZURE_MAI_DEPLOYMENT no .env global."""
import base64, json, os
from pathlib import Path
import requests
from dotenv import load_dotenv
import prompts_tipos as P

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
EP, KEY, DEP = os.environ["AZURE_MAI_ENDPOINT"].rstrip("/"), os.environ["AZURE_MAI_KEY"], os.environ["AZURE_MAI_DEPLOYMENT"]
AQUI = Path(__file__).parent
SAIDA = AQUI / "resultados" / "prompts5"
chave = json.loads((SAIDA / "chave.json").read_text(encoding="utf-8"))
for foto, c in chave.items():
    letra = next(l for l, v in c["letras"].items() if v == "MAI")
    out = SAIDA / f"{foto}_{letra}.png"
    if out.exists():
        continue
    prompt = P.BASE + P.TIPOS[c["tipo"]] + P.COMUM
    with open(AQUI / "fotos_teste" / f"{foto}.jpg", "rb") as f:
        r = requests.post(f"{EP}/mai/v1/images/edits", headers={"api-key": KEY},
                          data={"model": DEP, "prompt": prompt}, files=[("image", (f"{foto}.jpg", f, "image/jpeg"))], timeout=300)
    if r.status_code != 200:
        print(foto, letra, "ERRO", r.status_code, r.text[:200]); continue
    d = [o for o in r.json().get("data", []) if "b64_json" in o]
    if d:
        out.write_bytes(base64.b64decode(d[0]["b64_json"])); print(foto, letra, "ok")
    else:
        print(foto, letra, "formato inesperado", str(r.json())[:200])
