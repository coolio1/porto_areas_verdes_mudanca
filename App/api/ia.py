"""Fornecedores de imagem do redesenho: MAI-Image-2.7-Flash (Azure Foundry) primeiro, NB2 (OpenRouter) de reserva
quando o MAI recusa (filtro de segurança) ou falha. Chaves só do ambiente / .env global; nunca no código.
gerar(foto_jpeg, prompt) -> (bytes_imagem, fornecedor, custo_usd). Lança IAIndisponivel se ambos falharem."""
import base64, os
from pathlib import Path

import httpx

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[3] / ".env")
except Exception:
    pass

CUSTO = {"mai": 0.02, "nb2": 0.068}  # medido/estimado em 2026-12-08
NB2 = "google/gemini-3.1-flash-image"


class IAIndisponivel(Exception):
    pass


def _falso() -> bytes:
    """Só para testes de ponta a ponta (PV_IA_FALSO=1): imagem sintética, sem custo nem rede."""
    import io
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (1024, 768), (40, 150, 80)).save(b, "PNG")
    return b.getvalue()


def configurado() -> bool:
    return bool(os.environ.get("PV_IA_FALSO")) or bool(os.environ.get("AZURE_MAI_KEY") and os.environ.get("AZURE_MAI_ENDPOINT")) or bool(os.environ.get("OPENROUTER_API_KEY"))


def _mai(foto: bytes, prompt: str) -> bytes:
    ep, key, dep = os.environ["AZURE_MAI_ENDPOINT"].rstrip("/"), os.environ["AZURE_MAI_KEY"], os.environ["AZURE_MAI_DEPLOYMENT"]
    r = httpx.post(f"{ep}/mai/v1/images/edits", headers={"api-key": key}, data={"model": dep, "prompt": prompt},
                   files=[("image", ("foto.jpg", foto, "image/jpeg"))], timeout=300)
    if r.status_code != 200:
        raise IAIndisponivel(f"MAI {r.status_code}")
    d = [o for o in r.json().get("data", []) if "b64_json" in o]
    if not d:
        raise IAIndisponivel("MAI sem imagem")
    return base64.b64decode(d[0]["b64_json"])


def _nb2(foto: bytes, prompt: str) -> bytes:
    corpo = {"model": NB2, "modalities": ["image", "text"], "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(foto).decode()}}]}]}
    r = httpx.post("https://openrouter.ai/api/v1/chat/completions", headers={"Authorization": "Bearer " + os.environ["OPENROUTER_API_KEY"]}, json=corpo, timeout=300)
    if r.status_code != 200:
        raise IAIndisponivel(f"NB2 {r.status_code}")
    imgs = r.json()["choices"][0]["message"].get("images") or []
    if not imgs:
        raise IAIndisponivel("NB2 sem imagem")
    return base64.b64decode(imgs[0]["image_url"]["url"].split(",", 1)[1])


def gerar(foto: bytes, prompt: str, primeiro: str = "mai") -> tuple[bytes, str, float]:
    """`primeiro`: fornecedor a tentar antes (a repetição depois de uma avaliação reprovada usa o outro modelo, «nb2»)."""
    if os.environ.get("PV_IA_FALSO"):
        return _falso(), "falso", 0.0
    ordem = ["nb2", "mai"] if primeiro == "nb2" else ["mai", "nb2"]
    chaves = {"mai": "AZURE_MAI_KEY", "nb2": "OPENROUTER_API_KEY"}
    fun = {"mai": _mai, "nb2": _nb2}
    for f in ordem:
        if os.environ.get(chaves[f]):
            try:
                return fun[f](foto, prompt), f, CUSTO[f]
            except Exception:
                pass
    raise IAIndisponivel("sem fornecedor disponível")
