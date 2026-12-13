"""Avaliação do redesenho depois de gerado: um modelo de visão compara o «antes» (cópia saneada) com o «depois» e diz se
ficou minimamente bem face ao pedido. Só vê imagens já sem caras/matrículas (antes saneado; depois só se o detector não achou nada).
avaliar(antes_jpeg, depois_bytes, pedido) -> {"ok": bool|None, "problemas": [pt], "evitar": "frase em inglês"}; ok=None = não foi possível avaliar
(nunca bloqueia: quem chama trata como «sem avaliação»). Chave só do ambiente/.env global."""
import base64, json, os, re
from pathlib import Path

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
except Exception:
    pass

MODELO = "anthropic/claude-opus-5.5"  # ZDR na OpenRouter; testado 2026-12-13: Haiku/Gemini Argon deixam passar carros no passeio, Sonnet reprova tudo, Opus acerta
CUSTO = 0.02  # estimado: 2 imagens ≤1280 px + resposta curta, a 4/20 USD por M

PROMPT = """You check an AI-edited street photo. Image 1 is the ORIGINAL street photo, image 2 is the AI EDIT of it.
The citizen asked for this change: {pedido}

Judge only clear, visible defects. Fail the edit (ok=false) if ANY of these is true:
1. the requested change is not visibly present, or is only a tiny detail;
2. buildings, monuments or sky were changed without being asked (changes to kerbs, lanes and pavements needed for the request are fine; deleted shop signs or graffiti on walls do not matter);
3. vehicles (cars, buses, motorbikes) stand on a pavement, plaza, cycle track or pedestrian area, or a vehicle appears where it cannot be;
4. letters, words, numbers or signs with text were added or are gibberish (existing signs from the original do not count);
5. objects are distorted, melted, duplicated, floating or impossible (trees growing from asphalt, benches in traffic lanes, people deformed);
6. the result does not look like a believable photo of the same place.
Be strict but fair: small imperfections do not fail an edit.

First look at image 2 carefully: where exactly do vehicles stand, is there any text, what changed compared with image 1. Answer ONLY with JSON: {{"vistoria": "2-3 short sentences on what you see in image 2 and what changed", "ok": true|false, "problemas": ["short defect in European Portuguese", ...], "evitar": "one English sentence telling an image model what to avoid next time, empty if ok"}}"""


def _b64(b: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(b).decode()


def avaliar(antes: bytes, depois: bytes, pedido: str) -> dict:
    if os.environ.get("PV_IA_FALSO"):
        return {"ok": True, "problemas": [], "evitar": ""}
    if os.environ.get("PV_AVALIACAO") == "0" or not os.environ.get("OPENROUTER_API_KEY"):
        return {"ok": None, "problemas": [], "evitar": ""}
    corpo = {"model": MODELO, "temperature": 0, "max_tokens": 2000, "messages": [{"role": "user", "content": [
        {"type": "text", "text": PROMPT.format(pedido=pedido[:400])},
        {"type": "image_url", "image_url": {"url": _b64(antes)}}, {"type": "image_url", "image_url": {"url": _b64(depois)}}]}]}
    try:
        r = httpx.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]}, json=corpo, timeout=60)
        r.raise_for_status()
        txt = r.json()["choices"][0]["message"]["content"]
        j = json.loads(re.search(r"\{.*\}", txt, re.S).group(0))
        return {"ok": bool(j["ok"]), "problemas": [str(p)[:120] for p in (j.get("problemas") or [])][:4], "evitar": str(j.get("evitar") or "")[:300]}
    except Exception as e:
        print("avaliacao falhou:", repr(e)[:200])
        return {"ok": None, "problemas": [], "evitar": ""}
