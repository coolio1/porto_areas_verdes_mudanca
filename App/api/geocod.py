"""Nome da rua por geocodificação inversa (Nominatim/OSM). Só lat/lon saem do servidor; sem foto nem texto.
Falha, atraso ou PV_GEOCOD=0 → None (o contributo fica sem rua; nunca bloqueia o envio)."""
import json, os, threading, time, urllib.parse, urllib.request

URL = "https://nominatim.openstreetmap.org/reverse"
_lock = threading.Lock()
_ultimo = 0.0  # política do Nominatim: no máximo 1 pedido por segundo


def rua(lat: float, lng: float) -> str | None:
    global _ultimo
    if os.environ.get("PV_GEOCOD", "1") == "0":
        return None
    if not _lock.acquire(timeout=2):  # fila: não prende threads do servidor à espera (rajada de envios); sem rua
        return None
    try:
        espera = 1.1 - (time.monotonic() - _ultimo)
        if espera > 0:
            time.sleep(espera)
        _ultimo = time.monotonic()
        try:
            q = urllib.parse.urlencode({"format": "jsonv2", "lat": f"{lat:.5f}", "lon": f"{lng:.5f}", "zoom": 17, "accept-language": "pt"})
            req = urllib.request.Request(f"{URL}?{q}", headers={"User-Agent": "PortoVerde-sugestoes/1.0"})
            with urllib.request.urlopen(req, timeout=3) as r:
                a = json.load(r).get("address", {})
        except Exception:
            return None
    finally:
        _lock.release()
    nome = a.get("road") or a.get("pedestrian") or a.get("footway") or a.get("square")
    return str(nome)[:120] if nome else None
