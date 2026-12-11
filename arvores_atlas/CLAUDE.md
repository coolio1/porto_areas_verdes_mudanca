# Atlas das árvores (`/arvores/`; `arvores_atlas/`)
Página própria (réplica adaptada de «A forest in the grid», Barcelona), à parte do mapa único (pedido do utilizador, 2026-12-02).

Desenho (aprovado 2026-12-03; pedidos do utilizador de 2026-12-03, salvo outra data):
- **Vista única, sem scroll de narrativa**: painel à esquerda; mapa (canvas ou tabela HTML) sempre visível à direita.
- **Só 2 níveis**: barra do site + `.menu2` com 9 vistas à vista (`--n:3`), nomes de 1 palavra: Espécies, Idades, Sombra, Calor, Plantar, Freguesias, Escolas, Classificadas, Casos. Sem vista «Árvores» (o total está no canto do mapa); o atlas abre em Espécies.
- Cada vista = 1 `.parte` com 1 `.passo` no `template.html` (`data-id` = âncora `#sombra`). «Fontes e método» = botão pequeno no rodapé do painel (9.ª secção, fora do menu).
- **Sem ícones de copa, sem fotos, sem pontos/«Seguinte», sem selectores sobre o mapa, sem a ideia das «pragas».**
- **Mapa da vista Espécies colorido por género (sem filtro).** Regra geral: mapa de pontos com categoria (género, espécie, idade) → colorir por categoria por defeito; verde único só como fundo ou com filtro activo.
- **Género, espécie e «Invasoras» = um só filtro** na vista Espécies (pesquisa + réguas dos 8 géneros + atalhos de 8 espécies), com ficha automática (freguesia dominante, % junto a rua, % ≤10 anos vs total; calculada no JS). Idade: vista Idades (histograma). Tira «Filtros» sob o menu mostra os activos; valem em todas as vistas de mapa.
- Os 3 achados saem do Python (`ach_*`, `nov_max_*`) e estão em Espécies, Idades e Freguesias.
- Leigo, termos explicados; ruas OSM esbatidas. Sem prancha de plantações/abates nem abrigos (sem séries temporais).
- Tipografia = gramática «folha» (`docs/template-pagina.md`; **regra para toda a página nova de dados/mapa**): Plex conforme «Estilo único»; itálico só em nomes científicos e na 2.ª parte do título (a verde, em `<em>`); `hyphens:none`; fontes vêm de `moldura.js` com `data-menu="barra"`; filetes de 1 px, cantos rectos, palco `#E9EEEE`.

Dados e geração:
- Fluxo: `python arvores_atlas/gerar_dados.py` (venv; descarrega CSV CMP e ruas Overpass se faltarem; ~40 s) → `python arvores_atlas/gerar_arvores.py` → `arvores/index.html` (nunca editar à mão; números do texto saem de `{{chave}}` em `template.html`).
- Testes: `pytest arvores_atlas/tests` (venv) + `python arvores_atlas/tests/pw_atlas.py` (Playwright em `file://`: filtros, 8 vistas, Fontes, 375 px e 1440 px).
- `saida/extras.json` (`gerar_extras.py`, junto em `gerar_arvores.juntar_extras`) alimenta: tabela de Freguesias (copa LiDAR, árvores novas 0-10 anos), vista Escolas (escolas/hospitais a 50 m; raio escolha nossa; OSM incompleto nas creches), lista de casos (`/casos/<slug>/`). Análise 30-20-10 (família sem fonte, não calculada): nos dados, sem vista.
- Rede prioritária do Plano (fig. 68, p. 129) e ruas arborizáveis: só figura, a CMP não publica geometria; **não desenhar** (traçar a figura = inventar geometria).
- Entrada do site (`index.html`): figura e cartão «Árvores» alimentados por `_data/inicio_arvores.json` e `assets/images/inicio/mapa-arvores.png` (`gerar_inicio_arvores.py`; gravação directa falha → `PV_SAIDA=<scratchpad>` e `cp`).
- Dados CMP (1 Out 2026): 71 622 árvores no concelho; só **classe de idade** (não há ano de plantação); sem freguesia nem rua (junção espacial).
- Plano de Arborização (CMP 2025, Downloads): só números de 2021 e árvores de rua; **nunca somar nem comparar directamente** com o inventário (memória `project_tema_arvores`). Sem meta de 15 %/espécie no Plano.
- Invasoras: anexo II do DL 92/2019 (só as sem asterisco; `INVASORAS_DL92` em `gerar_dados.py`; 13 nomes, 3 553 árvores). Eucalipto-comum: o Plano chama-lhe invasora mas não consta do anexo (2019); não contar. Lei 25/2023 (lida no DR, 2026-12-02) só mexe nos peixes: plantas inalteradas.
- Autóctone/alóctone: sem fonte, não classificar.
- Ruas com árvore: 7 m → 15,3 %, 10 m → 30,8 %, 15 m → 43,4 % (`PV_RAIO_RUA`); escolher o raio pelo resultado do Plano = afinar ao alvo.
- **Vista «Calor» (2026-12-04, pedido do utilizador):** temperatura de superfície de verão (Landsat 8/9, mediana Jun-Set 2019-2025, GEE só raster) × copa LiDAR em células de 90 m; copa repartida em «parques e ruas» (parques + ruas OSM a 7 m) e «fora de parques e ruas» (não separa privado de público). `python arvores_atlas/obter_lst.py` (Python do sistema, tem `ee`) → `dados/lst_verao.tif`; `gerar_calor.py` (venv) → `saida/calor.json`. Mostrar sempre «por zona, não por rua» e «associação, não prova»; copa fora de parques e ruas ≈ sem efeito depois de descontar o edificado.
- **Vista «Plantar» (2026-12-04, pedido do utilizador):** as 18 ruas que o texto do Plano nomeia (p. 117 e cap. 6, ruas-protótipo) com a copa e o calor de hoje; nomes do texto, geometria do OSM por nome exacto (`gerar_plano.py` → `saida/plano.json`; precisa do `S:\`). O Plano diz «troços» sem os delimitar: mede-se a rua inteira, dizê-lo sempre.
- **Fotos nas fichas das classificadas (2026-12-04, pedido do utilizador; «uma foto por árvore»):** Mapillary (CC BY-SA 4.0, `MAPILLARY_TOKEN`), `python -X utf8 arvores_atlas/obter_fotos.py` (Python do sistema) → `arvores/fotos/<id>.jpg` + `saida/fotos.json`. Critério 8-25 m e ≤ 15° (com 4-30 m e 30° só ~metade mostrava a árvore); 2.ª camada, 4-30 m e ≤ 30°, marcada «aprox» na ficha. 139 de 238 têm foto, 66 certas; crédito na ficha e nas Fontes. Rever uma amostra a olho antes de gravar.
