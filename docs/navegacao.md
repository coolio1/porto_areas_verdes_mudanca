## Navegação entre páginas

- **Todas as páginas** têm o menu e o rodapé, desenhados por `assets/js/moldura.js` (única fonte; a raiz deduz-se do `src` do script). Mudar o menu = editar esse ficheiro.
- Cada página liga-o com `<script src="<raiz>/assets/js/moldura.js" data-pagina="<caminho>">` (geradores: `nav.get_nav(caminho, depth)`; Jekyll: `_layouts/default.html`). Opções `data-menu`, `data-rodape`, `data-fontes`: cabeçalho do JS.
- A página activa acende sozinha; abas e fontes por página: `ABAS`, `ALIAS`, `FONTES` no JS.

- **Mapas:** a nav tem uma só entrada «Mapas» (`mapa_unico/mapa_unico.html`); os 4 temas são separadores dentro da página.
  Ligações directas: `mapa_unico/mapa_unico.html#tema=<hoje|acessibilidade|historico|privado>`. As páginas antigas são redirects (`mapa_unico/gerar_stubs.py`).

## Regras de página (2026-12-03, pedidos do utilizador)
- **Menu principal** = barra do site «Herbário»: papel, uma cor por secção, activa cheia, sem preto; igual em TODAS as páginas; `.pv-barra` só em `porto-verde.css`, nenhuma página a reestila. Excepção: a entrada `index.html` já é o menu e fica sem barra (pedidos do utilizador, 2026-12-03).
- Rodapé: «Porto Verde» (nunca o nome pessoal do utilizador) e fontes curtas por página (`FONTES` no JS).
- Componente global novo (barra, rodapé, fonte) → ver TODOS os tipos de página antes de dar por feito: entrada, mapa único, atlas, folhas (casos, Mobilidade, artigos), texto (Sobre, artigo, caso, ficha 50 Espaços).
