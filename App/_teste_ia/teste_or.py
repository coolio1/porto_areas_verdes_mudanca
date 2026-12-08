"""Teste de redesenho de rua via OpenRouter. Uso: python -X utf8 teste_or.py <modelo> <foto> <saida.png> "<instrução>" """
import base64
import json
import os
import sys
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
modelo, foto, saida, instrucao = sys.argv[1:5]
b64 = base64.b64encode(Path(foto).read_bytes()).decode()
corpo = {
    "model": modelo,
    "modalities": ["image", "text"],
    "messages": [{"role": "user", "content": [
        {"type": "text", "text": "Edit this real street photo. Keep the buildings, camera angle, lighting and every existing element exactly as they are; "
         "change only what is asked. Photorealistic, no text, no people added. Request: " + instrucao},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
    ]}],
}
req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(corpo).encode(),
                             headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"], "Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=240) as r:
    assert r.status == 200, r.status
    d = json.loads(r.read())
m = d["choices"][0]["message"]
imgs = m.get("images") or []
gravou = False
for im in imgs:
    url = im["image_url"]["url"]
    Path(saida).write_bytes(base64.b64decode(url.split(",", 1)[1]))
    gravou = True
    break
print("gravou:", gravou, "| texto:", (m.get("content") or "")[:120].replace("\n", " "), "| uso:", d.get("usage"))
