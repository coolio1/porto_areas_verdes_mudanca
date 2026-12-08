"""Pedido de redesenho por tipo (6 tipos de espaço físico). Uso: python -X utf8 prompts_tipos.py  (testa cada tipo numa foto com o NB2)."""
import base64, json, os, urllib.request
from pathlib import Path
from dotenv import load_dotenv

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # App/: fonte única dos prompts em api/prompts_ia.py
from api.prompts_ia import BASE, COMUM, TIPOS  # noqa: E402
TIPOS_V2 = {
    "arvores": "Replace the parking lane with a continuous planted strip of mature London plane and lime trees, 12-15 m tall, crowns meeting overhead; dappled shade on facades and paving, permeable granite setts and low understorey planting at the trunks, tree pits flush with the footway.",
    "ciclovia": "Add a 2.2 m two-way cycle track at footway level, separated from traffic by a 60 cm planted kerb; smooth muted-green asphalt, Portuguese cycle markings, one parent with a child seat and one older rider, with a clear zone at the door side of parked cars.",
    "corredor-bus": "Turn the kerbside lane into a bus-only lane in muted red-brown asphalt with BUS marking, a level-boarding stop with a slim glass shelter, bench and real-time sign, and one STCP-style city bus approaching; private cars only in the remaining lane.",
    "passeio-largo": "Widen the footway to about 3 m by removing the parking lane, repaved in Porto-style granite slabs and calcada, flush kerbs at the crossing, tactile paving, lamp posts and signs realigned to a single furniture strip so a wheelchair and a pram pass side by side.",
    "bancos": "Create a small sitting place in the widest part of the footway: two timber benches with backrests and armrests facing each other under a new tree, a drinking fountain and a bin, leaving a 2 m clear walking path.",
    "passadeira": "Add a raised zebra crossing at footway level across the full carriageway, with kerb build-outs that shorten the crossing, tactile paving, low planting at the corners keeping sightlines open and warm-white lighting on the crossing; approaching vehicles visibly slowed.",
}
FOTO = {"arvores": "antas", "ciclovia": "boavista", "corredor-bus": "constituicao", "passeio-largo": "marques", "bancos": "campo24", "passadeira": "cedofeita"}
if __name__ == "__main__":
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
    aqui = Path(__file__).parent
    saida = aqui / "resultados" / "tipos2"; saida.mkdir(parents=True, exist_ok=True)
    custo = 0
    for t, pedido in TIPOS.items():
        b64 = base64.b64encode((aqui / "fotos_teste" / f"{FOTO[t]}.jpg").read_bytes()).decode()
        corpo = {"model": "google/gemini-3.1-flash-image", "modalities": ["image", "text"], "messages": [{"role": "user", "content": [
            {"type": "text", "text": BASE + pedido + COMUM}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}]}
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=json.dumps(corpo).encode(),
                                     headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"], "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=240) as r:
            assert r.status == 200, r.status
            d = json.loads(r.read())
        imgs = d["choices"][0]["message"].get("images") or []
        if imgs:
            (saida / f"{t}.png").write_bytes(base64.b64decode(imgs[0]["image_url"]["url"].split(",", 1)[1]))
        custo += (d.get("usage") or {}).get("cost", 0) or 0
        print(t, "ok" if imgs else "sem imagem", flush=True)
    print("custo", round(custo, 3))
