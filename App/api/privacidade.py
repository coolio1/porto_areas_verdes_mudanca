"""Desfoque de caras (YuNet, OpenCV) e de matrículas (OCR só com padrão estrito) na imagem pública.

esbater(im) -> (imagem, info); info = {"caras": n, "matriculas": n, "falhou": bool}.
Política (defesa em profundidade; nenhum detector tem 100 % de recall):
 1. caras: YuNet (`modelos/face_detection_yunet_2023mar.onnx`, MIT, opencv_zoo) com limiar baixo (recall > precisão) e margem generosa;
 2. matrículas: texto do OCR (rapidocr, opcional) só se casar com o padrão português XX-XX-XX; sem OCR instalado, só caras;
 3. a imagem toda é reduzida a 640 px e levemente suavizada: caras e matrículas pequenas ou longe ficam ilegíveis;
 4. se um detector falhar: desfoque total (nunca publica sem filtro).
"""
import threading
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

LADO = 640
MODELO = Path(__file__).resolve().parent / "modelos" / "face_detection_yunet_2023mar.onnx"
# Matrícula portuguesa XX-XX-XX em qualquer ponto do texto lido (o OCR junta ruído ou a letra «P» da faixa europeia),
# ou qualquer bloco de 5 a 8 caracteres com letras E algarismos (matrículas estrangeiras, ex. «1234 ABC»).
PADRAO = re.compile(r"[A-Z0-9]{2}[-\s.·]?[A-Z0-9]{2}[-\s.·]?[A-Z0-9]{2}")
PADRAO_GENERICO = re.compile(r"(?=[A-Z0-9 .·-]*[A-Z])(?=[A-Z0-9 .·-]*[0-9])[A-Z0-9][A-Z0-9 .·-]{3,10}[A-Z0-9]")


def _parece_matricula(texto: str) -> bool:
    t = re.sub(r"\s+", "", str(texto).upper())
    if len(t) < 5 or len(t) > 14:
        return False
    return bool(PADRAO.search(t) and re.search(r"[0-9]", t) and re.search(r"[A-Z]", t)) or bool(PADRAO_GENERICO.fullmatch(t))
LIMIAR = 0.45


_TRINCO = threading.Lock()


@lru_cache(maxsize=1)
def _yunet():
    import cv2
    return cv2.FaceDetectorYN.create(str(MODELO), "", (320, 320), LIMIAR, 0.3, 5000)


_OCR = None


def _ocr():
    """OCR das matrículas; a falha não fica em cache (tenta de novo no pedido seguinte)."""
    global _OCR
    if _OCR is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _OCR = RapidOCR()
        except Exception:
            return None
    return _OCR


def _caras(im: Image.Image) -> list[tuple[int, int, int, int]]:
    """Caras em coordenadas de `im`; detecta em ampliação (a 1280 px de lado maior) para apanhar as pequenas."""
    esc = 1280 / max(im.size)
    g = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    arr = np.asarray(g)[:, :, ::-1].copy()  # BGR
    with _TRINCO:  # a instância do YuNet não é segura entre threads
        det = _yunet()
        det.setInputSize((g.width, g.height))
        _, faces = det.detect(arr)
    out = []
    for f in (faces if faces is not None else []):
        x, y, w, h = f[:4] / esc
        out.append((int(x), int(y), int(w), int(h)))
    return out


def _matriculas(im: Image.Image, exigir: bool = False) -> list[tuple[int, int, int, int]]:
    """`exigir=True`: sem OCR levanta erro (quem envia a imagem a terceiros não pode seguir sem ver as matrículas)."""
    ocr = _ocr()
    if ocr is None:
        if exigir:
            raise RuntimeError("OCR indisponível")
        return []
    esc = 1280 / max(im.size)
    g = im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)
    res, _ = ocr(np.asarray(g))
    out = []
    for caixa, texto, _c in (res or []):
        if _parece_matricula(texto):
            xs = [p[0] for p in caixa]; ys = [p[1] for p in caixa]
            out.append((int(min(xs) / esc), int(min(ys) / esc), int((max(xs) - min(xs)) / esc), int((max(ys) - min(ys)) / esc)))
    return out


def _cobrir(im: Image.Image, caixa, margem: float):
    x, y, w, h = caixa
    mx, my = int(w * margem), int(h * margem)
    box = (max(0, x - mx), max(0, y - my), min(im.width, x + w + mx), min(im.height, y + h + my))
    if box[2] <= box[0] or box[3] <= box[1]:
        return
    r = max(8, (box[2] - box[0]) // 2)
    im.paste(im.crop(box).filter(ImageFilter.GaussianBlur(r)).filter(ImageFilter.GaussianBlur(r)), box)


def detectar(im: Image.Image) -> dict:
    """Só detecta (não altera a imagem): {'caras', 'matriculas', 'falhou'}. Falha do detector → falhou=True (quem chama trata como dúvida)."""
    im = im.convert("RGB"); im.info.clear()
    im.thumbnail((1024, 1024))  # a resolução da imagem publicada (antes 640: caras pequenas passavam)
    try:
        return {"caras": len(_caras(im)), "matriculas": len(_matriculas(im, True)), "falhou": False}
    except Exception:
        return {"caras": 0, "matriculas": 0, "falhou": True}


def sanear_para_ia(im: Image.Image, lado: int = 1280) -> Image.Image:
    """Cópia para enviar ao fornecedor de imagem (terceiros): caras e matrículas cobertas só nas caixas, resto nítido, lado maior ≤ `lado`.
    Qualquer falha do detector levanta excepção: nunca se envia o original sem filtro."""
    im = im.convert("RGB"); im.info.clear()
    im.thumbnail((lado, lado))
    for c in _caras(im):
        _cobrir(im, c, 0.6)
    for m in _matriculas(im, True):
        _cobrir(im, m, 0.4)
    return im


def esbater(im: Image.Image) -> tuple[Image.Image, dict]:
    im = im.convert("RGB"); im.info.clear()
    im.thumbnail((LADO, LADO))
    info = {"caras": 0, "matriculas": 0, "falhou": False}
    try:
        caras = _caras(im)
        mats = _matriculas(im, True)  # sem OCR: desfoque total, nunca «sem matrículas» em silêncio
        for c in caras:
            _cobrir(im, c, 0.45)
        for m in mats:
            _cobrir(im, m, 0.35)
        info.update(caras=len(caras), matriculas=len(mats))
    except Exception:
        info["falhou"] = True
        return im.filter(ImageFilter.GaussianBlur(max(6, im.width // 60))), info
    return im.filter(ImageFilter.GaussianBlur(1.4)), info
