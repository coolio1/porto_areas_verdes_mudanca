"""Partes comuns dos geradores de HTML de acessibilidade/conversão (PNG colorido, mapas de fundo, modelos)."""
import os
import re

import numpy as np
from PIL import Image

BASEMAPS = [
    ("CartoDB Positron", "https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"),
    ("CartoDB Dark", "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"),
    ("OpenStreetMap", "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"),
    ("Satélite", "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"),
]


def basemap_options():
    """<option> de cada mapa de fundo; o primeiro vem seleccionado."""
    return "".join(
        f'<option value="{url}"{"selected" if i == 0 else ""}>{name}</option>'
        for i, (name, url) in enumerate(BASEMAPS)
    )


def make_colored_png(src_path, dst_path, hex_color):
    """Aplica cor sólida à máscara alpha e guarda PNG colorido."""
    if not os.path.exists(src_path):
        return False
    arr = np.array(Image.open(src_path).convert('RGBA'))
    r, g, b = int(hex_color[1:3], 16), int(hex_color[3:5], 16), int(hex_color[5:7], 16)
    alpha = arr[:, :, 3].copy()
    arr[:, :, :3] = [r, g, b]
    arr[:, :, 3] = alpha
    Image.fromarray(arr).save(dst_path)
    return True


def render_template(nome_modelo, valores):
    """Lê o modelo `nome_modelo` (junto a este ficheiro) e troca cada marcador @@CHAVE@@ pelo valor.

    Passagem única (re.sub): os valores inseridos (GeoJSON, JS) nunca são re-lidos
    como marcadores e as chaves { } de CSS/JS ficam intactas.
    """
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), nome_modelo)
    with open(caminho, "r", encoding="utf-8") as f:
        modelo = f.read()
    return re.sub(r"@@(\w+)@@", lambda m: str(valores[m.group(1)]), modelo)
