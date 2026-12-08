"""Pedido de redesenho por tipo (6 tipos de espaço físico). Uso: python -X utf8 prompts_tipos.py  (testa cada tipo numa foto com o NB2)."""
import base64, json, os, urllib.request
from pathlib import Path
from dotenv import load_dotenv

BASE = ("Edit this real street photo. Keep the buildings, camera angle, lighting, weather, perspective, road layout and every existing element and person exactly as they are; "
        "do not remove or add people or vehicles; change only what is asked, keep it at realistic human scale and the street's real width. Photorealistic, no text, no labels. Request: ")
TIPOS = {
    "arvores": "Plant a few mature street trees along the edge of the sidewalk, with tree pits in the pavement, spaced about 8 metres apart.",
    "ciclovia": "Add a protected two-way cycle lane along one side of the road, in a distinct colour, separated from traffic by a low kerb, taking the space from a parking or traffic lane.",
    "corredor-bus": "Turn one traffic lane into a dedicated bus lane painted in red-brown with a bus lane marking, and place one modern bus on it.",
    "passeio-largo": "Widen the sidewalk by about one metre by extending the kerb into the road (parking lane), keeping the same paving style.",
    "bancos": "Add two or three simple wooden benches with backrests on the sidewalk, facing the street, with a clear walking path left free.",
    "passadeira": "Add a zebra pedestrian crossing across the road at the most natural spot, with kerb ramps on both sides.",
}
FOTO = {"arvores": "antas", "ciclovia": "boavista", "corredor-bus": "constituicao", "passeio-largo": "marques", "bancos": "campo24", "passadeira": "cedofeita"}
if __name__ == "__main__":
    load_dotenv(Path(r"C:\Users\quent\OneDrive\Claude\.env"))
    aqui = Path(__file__).parent
    saida = aqui / "resultados" / "tipos"; saida.mkdir(parents=True, exist_ok=True)
    custo = 0
    for t, pedido in TIPOS.items():
        b64 = base64.b64encode((aqui / "fotos_teste" / f"{FOTO[t]}.jpg").read_bytes()).decode()
        corpo = {"model": "google/gemini-3.1-flash-image", "modalities": ["image", "text"], "messages": [{"role": "user", "content": [
            {"type": "text", "text": BASE + pedido}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}]}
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
