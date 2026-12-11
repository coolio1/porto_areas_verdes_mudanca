# Fluxo rápido: regenerar HTML

**Novo fluxo para desenvolvimento rápido — editar parques/candidatos e ver mudanças em ~2s:**

```bash
# Editar parques e jardins
nano acessibilidade/parques_porto.geojson

# Regenerar acessibilidade_verde.html (reutiliza PNGs em cache)
cd acessibilidade
python regenerar_html.py
# F5 no browser para recarregar

# Editar candidatos a conversão
nano acessibilidade/candidatos_conversao.geojson

# Regenerar conversao_verde.html (reutiliza PNGs + metadados)
python regenerar_conversao_html.py
# F5 no browser para recarregar
```

**Scripts novos:**
- `acessibilidade/regenerar_html.py` — regenera acessibilidade_verde.html (~2s)
- `acessibilidade/regenerar_conversao_html.py` — regenera conversao_verde.html (~2s)

**Fluxo completo (quando pronto com cálculos):**
```bash
python acessibilidade/acessibilidade_verde.py        # ~1-2 min (GEE + 2SFCA + HTML)
python acessibilidade/analise_conversao_verde.py     # ~1-2 min (proximidade + HTML)
```

**Arquitectura:** GeoJSONs são lidos do disco e embutidos inline nos templates HTML (nunca `fetch()` — bloqueia em `file://`). Scripts rápidos regeneram HTML sem recalcular PNGs. Se faltarem PNGs em cache, o utilizador avisa-se e deve correr acessibilidade_verde.py ou analise_conversao_verde.py.

## Ao alterar parques — regeneração do cache de PNGs
`acessibilidade/` usa PNGs em cache em `acessibilidade/layers/`. **Ao alterar parques** (adicionar, remover, editar geometria):
1. Editar `parques_porto.geojson` (polígonos PDM ou OSM; ficheiro grande → por script, §«Operações em dados geoespaciais»).
2. **Apagar os PNGs em cache** dependentes: `layers/verde_publico.png`, `layers/verde_pago.png`, `layers/acessibilidade_2sfca.png`, `layers/proximidade_300m.png`, `layers/kernel_300.npy`, `layers/reach_300.npy`.
3. `python acessibilidade_verde.py` (só regenera PNGs que não existam).
4. **Depois**: regenerar o verde privado (abaixo).
