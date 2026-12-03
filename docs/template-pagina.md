# Template de página «folha» (Mobilidade, Artigos, Horrores e sucessos)

Todas as páginas de leitura e dados partilham o mesmo topo; mudar em `assets/css/folha.css` = mudar em todas.

## Anatomia
1. **Mesa** `#E6EDEB` + **barra** do site «Herbário» (papel, 56 px, uma cor por secção em traço de 4 px no topo, activa cheia com a sua cor; sem preto; ÚNICA, igual em todas as páginas incluindo mapa único e casos; só em `porto-verde.css`, cores em `CORES` de `moldura.js`, nunca reestilada por página) (`moldura.js`, `data-menu="barra"`, `data-rodape="leitura"`).
2. **Folha** de filete (1,5 px + filete interior) com quadrícula A–H em cima e em baixo.
3. **Título** (fila 1, `.tit`): `h1` Plex Sans 700 34 px; **2.ª parte em `<em>`** = Plex Serif itálico 400, a verde (`--marca`); por baixo 1–2 frases 13,5 px; à direita (opcional) abas ou contagem.
4. **Conteúdo** em filas (`.fila` > `.p`), filetes de tinta, etiquetas mono, sem sombras nem cantos redondos.
5. **Rodapé** «leitura» (uma linha sob a folha).

## Como usar
- **Páginas Jekyll:** `folha: true` no front matter (o `default.html` põe `body.folha-pg` e liga `folha.css`) e
  `{% include folha-abre.html titulo="…" em="…" texto="…" lado=lado_ %}` … `{% include folha-fecha.html %}`
  (`lado_` = `{% capture lado_ %}…{% endcapture %}`, HTML opcional à direita). Exemplos: `artigos/index.html`, `casos/lista/index.html`.
- **Páginas geradas (Mobilidade):** marcação própria em `gerar_*.py`, mesmas classes (`.pg .folha .int .fila .p.tit`).
- **Mapa de Horrores e sucessos (`/casos/`):** não usa `folha.css` (colide com `estilo.css`); replica a folha em `.dos-*` de `mapa_unico/src/estilo.css`. Mudar o topo → mudar nos dois sítios.
- Cores de capítulo/dados nunca no cromo. Título sempre sem hífen em fim de linha (`hyphens:none`).

## Menus (regra do site, 2026-12-03; vale para toda a página nova)
- **Principal** = a barra do site (`moldura.js`). **Secundário** = o menu da página específica, componente `.menu2` (`assets/css/menu2.css`, ligado por `moldura.js`), com a aparência dos separadores do mapa único: colunas iguais à largura do painel, ícone de linha fina (24 px, traço 1,6, geométrico, como os de `mapa_unico/src/core.js`) por cima do nome, filetes finos, activo com traço de 3 px no topo na cor-guia.
- **Só estes 2 níveis.** Nunca separadores + submenu, pontos de progresso, «Anterior/Seguinte» nem selectores sobre o mapa; escolhas (filtros) vão dentro do painel.
- Todas as vistas da página à vista no `.menu2`, lado a lado, **nomes de 1 palavra** (sem frases como «o que se planta»); «Fontes» nunca é vista: linha pequena no rodapé do painel.
- Marcação: `<nav class="menu2" style="--n:4"><a class="on" style="--c:#0B5232"><svg …/>Nome</a>…</nav>` (ou `<button aria-pressed="true">`); `--n` = colunas por linha (máx. 2 linhas), `--c` = cor-guia (as `--g-*` do mapa único).
- **Página de mapa com painel** (atlas das árvores): barra do site + painel à esquerda (`.menu2` no topo, texto da vista, linha de fontes no fim) + palco do mapa à direita; um painel, um menu.
