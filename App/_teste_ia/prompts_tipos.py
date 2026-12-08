"""Pedido de redesenho por tipo (6 tipos de espaço físico). Uso: python -X utf8 prompts_tipos.py  (testa cada tipo numa foto com o NB2)."""
import base64, json, os, urllib.request
from pathlib import Path
from dotenv import load_dotenv

BASE = ("Edit this real street photo. Keep the buildings, camera angle, lighting, weather, perspective, road layout and every existing element and person exactly as they are; "
        "keep every existing person and vehicle; change only what is asked, at realistic human scale. Request: ")
COMUM = (" Photorealistic, same weather as the original, no new buildings, nothing that hides existing doors or shop fronts. "
         "New trees only under open sky, never under roofs, canopies or balconies; shadows only from visible objects. "
         "Do not add new people except those explicitly requested; never remove existing people. "
         "Parked cars may be removed only where the change requires it. "
         "No logos, no brand liveries; the only allowed text is the road word BUS. "
         "Make the change clearly visible and bold, as a finished, well-designed street, not a timid tweak.")  # v3: revisão Opus 2026-12-08, por testar
TIPOS_V2 = {
    "arvores": "Replace the parking lane with a continuous planted strip of mature London plane and lime trees, 12-15 m tall, crowns meeting overhead; dappled shade on facades and paving, permeable granite setts and low understorey planting at the trunks, tree pits flush with the footway.",
    "ciclovia": "Add a 2.2 m two-way cycle track at footway level, separated from traffic by a 60 cm planted kerb; smooth muted-green asphalt, Portuguese cycle markings, one parent with a child seat and one older rider, with a clear zone at the door side of parked cars.",
    "corredor-bus": "Turn the kerbside lane into a bus-only lane in muted red-brown asphalt with BUS marking, a level-boarding stop with a slim glass shelter, bench and real-time sign, and one STCP-style city bus approaching; private cars only in the remaining lane.",
    "passeio-largo": "Widen the footway to about 3 m by removing the parking lane, repaved in Porto-style granite slabs and calcada, flush kerbs at the crossing, tactile paving, lamp posts and signs realigned to a single furniture strip so a wheelchair and a pram pass side by side.",
    "bancos": "Create a small sitting place in the widest part of the footway: two timber benches with backrests and armrests facing each other under a new tree, a drinking fountain and a bin, leaving a 2 m clear walking path.",
    "passadeira": "Add a raised zebra crossing at footway level across the full carriageway, with kerb build-outs that shorten the crossing, tactile paving, low planting at the corners keeping sightlines open and warm-white lighting on the crossing; approaching vehicles visibly slowed.",
}
# V3 = vencedora do teste cego de 2026-12-08 (5 fotos; V3 2 votos, V2 1, V3+passo A 0, 1 «original»); amostra pequena
TIPOS = {
    "arvores": "Plant a row of large mature street trees (12-15 m, trunks 40 cm, full green crowns reaching above the second-floor windows), one every 8-10 m along the nearest kerb, in flush tree pits with grilles, replacing the parked cars on that side. Show them in full leaf even if the photo is in autumn or winter. The trees are the dominant new element. No hedges, shrubs or ground planting strips.",
    "ciclovia": "Convert the nearest parking or traffic lane into a 2.5 m two-way cycle track raised to footway level, separated by a planted kerb with young trees, with white bicycle symbols; add one or two cyclists.",
    "corredor-bus": "Paint the nearest lane red-brown with one large BUS marking (exactly B-U-S, once) and a bus-lane sign, plus a boarding island stop with glass shelter and bench and one generic white city bus, no logos. The bus lane is reserved: no cars, vans or other vehicles in it, only the bus; private cars only in the remaining lanes.",
    "passeio-largo": "Rebuild a 4-5 m granite footway in place of parking, with a single strip for lamps and signs, trees and benches; wide enough for two prams; do not add people. Do not add any bus, bus lane, tram, rail, road markings or vehicle; if the space is a market, square or already pedestrian, only improve paving, trees and benches there.",
    "bancos": "Replace 2-3 parking spaces (or use the widest footway part) with a small pocket plaza: timber deck, benches facing each other, one tree under open sky, planters; keep a 2 m clear path.",
    "passadeira": "Raised table in granite setts across the whole junction or crossing point, build-outs with trees and low planting, sightlines open, painted zebra on top.",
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
