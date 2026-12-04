# GEE Porto — Espaços Verdes e Uso do Solo

## Credenciais
- **Todas as chaves** no `.env` global (`C:\Users\quent\OneDrive\Claude\.env`; desde 2026-11-17 inclui `GEE_PROJECT`, `CARTO_BASEMAPS_KEY`, `DGT_USER`, `DGT_PASS`), carregado no topo de `GEE/server.py` e de cada gerador (`load_dotenv(.../'..'/'.env')`); um `.env` local, se existir, sobrepõe. Já não há `.env` no projecto.
- `GEE_PROJECT` no `.env`, nunca hardcoded; asset paths em f-strings: `f'projects/{GEE_PROJECT}/assets/...'`.
- **`CARTO_BASEMAPS_KEY`** (`.env` global): sem chave, os mosaicos CARTO saem com marca de água «API KEY REQUIRED». `carto.py` (`aplicar_chave`/`com_chave`) junta `?key=` aos URLs `basemaps.cartocdn.com`; **todo gerador de mapa (também os novos) chama `aplicar_chave(html)` antes de gravar**.

## Estrutura do projecto
Raiz = site Jekyll/GitHub Pages; detalhe em `docs/estrutura.md`.
- **`mapa_unico/` = página única dos mapas (5 temas em separadores); as páginas antigas abaixo são redirects (`mapa_unico/gerar_stubs.py`)**: `mapa/` (Sentinel-2 2016-2025), `ndvi_historico/` (Landsat 1947-2024), `interiores/` (verde privado), `1947/` (classificação ortofoto), `animacao/`, `atropelamentos/` (dashboard + DB), `acessibilidade/` (pipeline 2SFCA + conversão).
- `layers/`, `layers_historico/` — layers partilhados na raiz; `docs/` — planos e specs (fora do Jekyll).
- `assets/js/moldura.js` (menu, abas da Mobilidade e rodapé: única fonte), `nav.py` (atalho que devolve a etiqueta `<script>`), `assets/css/porto-verde.css`, `check_leaflet_init.py`.

## Estilo único do site (2026-12-03, pedido do utilizador)
- **Só IBM Plex** (Sans interface e títulos 700, Serif texto, Mono rótulos); Schibsted Grotesk e Literata retiradas. `moldura.js` liga `plex.css` em todas as páginas.
- **Fundo = mesa `#E6EDEB` (`--pv-mesa`) em todas as páginas**, com o conteúdo numa «folha» de papel `#FAFAF7` com filete (`main` no `default.html`, `.caso`, `.e50`, folhas de `folha.css`); **mapa único e atlas também assentam na mesa (2026-12-03, pedido do utilizador): 12 px de mesa e filete à volta do painel+mapa no ecrã grande, ecrã inteiro só no telemóvel**; só a entrada ocupa o ecrã sem mesa. **Páginas `wide` (`main.wide`): o `main` não leva papel nem filete, a página desenha a folha** (o filete a toda a largura tapava a mesa em 50 Espaços, Artigos, casos). **«Porto Verde» na barra = o logótipo, nunca texto nem alterado.** Títulos de página = Plex Sans 700 (também nos casos). **Escala de letra única (2026-12-03, pedido do utilizador): 11,5 px (rótulos mono) / 13 (interface) / 15 (texto secundário) / 17 (texto corrido); títulos acima; nenhum tamanho entre degraus** (as ~40 variantes de 10 a 16 px foram encaixadas por script em todos os CSS, modelos e HTML gerados; tamanho novo = um destes quatro). Logótipo na barra = emblema + palavras em máscara (`inicio/emblema.png` + `wordmark-mascara.png`), como na entrada.
- **Tinta `#10212C`; cinzentos de texto só `#3E5260` (secundário) e `#56697A` (terciário)**; sem tintas quentes nem `#1B2420`/`#4B6270`. Rodapé único (`.pv-rodape--leitura` em `porto-verde.css`; só o mapa único tem a versão compacta). Botões/selectores: Plex Sans 13 px, 7×12, filete 1 px, activo = tinta cheia.
- Largura do texto corrido (Sobre 780 px, artigos 1000 px): por decidir.

## Navegação entre páginas
**Menus (2026-12-03):** principal = barra do site «Herbário» (excepto na entrada `index.html`, que já é o menu e fica sem barra; pedido do utilizador 2026-12-03) (papel, uma cor por secção, activa cheia; sem preto, pedido do utilizador 2026-12-03; igual em TODAS as páginas; `.pv-barra` só em `porto-verde.css`, nenhuma página a reestila);  secundário = `.menu2` (`assets/css/menu2.css`, aparência dos separadores do mapa único: ícone de linha + nome, traço de 3 px no activo), 1 só por página, vistas todas à vista, nomes de 1 palavra, nunca 3.º nível; regra completa em `docs/template-pagina.md`. Página nova → usar `.menu2`, não inventar menu.
Menu, abas e rodapé: `assets/js/moldura.js` em todas as páginas (`docs/navegacao.md`); os geradores só escrevem a etiqueta `<script>` (`nav.get_nav`). Rodapé: «Porto Verde» (nunca o nome pessoal do utilizador) e fontes curtas por página (`FONTES` no JS).

## Regras de organização
- **Cada script gera o seu HTML** — nunca editar HTMLs à mão.
- **Layers na raiz, não na pasta do script:** `layers/` (partilhada por `mapa/` e `interiores/`: o verde privado subtrai-se da mesma classificação Sentinel-2), `layers_historico/` (de `ndvi_historico/`); excepção `1947/layers/` (só de `1947/`, dentro da própria pasta).
- **Ficheiros de teste/debug** nunca nas pastas de layers; scripts obsoletos apagam-se (git e disco sincronizados).
- **`_config.yml` exclude** inclui: `*.py`, docs, .claude, .superpowers, `__pycache__/`, `*.bak`, `*.npy`, `*.npz`.
- **Cada sub-projecto tem a sua pasta** — nunca dados espalhados na raiz.
- **Links no `index.html`** apontam para o caminho dentro da pasta (ex: `atropelamentos/dashboard_atropelamentos.html`).

## Camadas de verde — definições e dependências
**Três camadas mutuamente exclusivas**; hierarquia parques > verde pago > verde privado; alterar parques → regenerar as outras.
1. **Parques e jardins** (`parques_porto.geojson`): verde de acesso público gratuito; fonte autoritativa. Polígonos **só** do PDM (fruição colectiva) ou OSM; **nunca do GEE** (buffers Sentinel/Landsat proibidos como geometria; §«Operações em dados geoespaciais»).
2. **Verde pago ou não usufruível** (`verde_pago.png`): pixels (a) em polígonos PDM das categorias verde de fruição colectiva, lúdico-produtiva, protecção e enquadramento, ou associada a equipamento — **excluindo** frente atlântica e ribeirinha; (b) verdes no Sentinel-2; (c) **fora** de qualquer parque/jardim.
3. **Verde privado** (`interior_subsistente.png`): pixels verdes no Sentinel-2 que **não** são parques/jardins, **nem** verde pago, **nem** estradas (logradouros, quarteirões, quintas privadas).

## Acessibilidade — pipeline de regeneração
`acessibilidade/` usa PNGs em cache em `acessibilidade/layers/`. **Ao alterar parques** (adicionar, remover, editar geometria):
1. Editar `parques_porto.geojson` directamente (preferir polígonos PDM ou OSM).
2. **Apagar os PNGs em cache** dependentes: `layers/verde_publico.png`, `layers/verde_pago.png`, `layers/acessibilidade_2sfca.png`, `layers/proximidade_300m.png`, `layers/kernel_300.npy`, `layers/reach_300.npy`.
3. `python acessibilidade_verde.py` — só regenera PNGs que não existam.
4. **Depois**: regenerar o verde privado (abaixo).

## Verde privado — pipeline de regeneração
`interiores/interiores_quarteiroes.py` (Sentinel-2 → subtrai parques e verde pago → máscara de estradas OSM → vectorização). Sem GEE: apagar `layers/interior_subsistente.png` e `layers/interior_perdido.png` e correr o script a partir da raiz. Passos completos e alternativa rápida: `docs/pipeline-verde-privado.md`.

## Regra 3-30-300 (`regra_303030/`; tema `regra` do mapa único)
- Unidade = edifício OSM (42 104). Dados pesados em `S:\3 30 300\dados` (`PV_REGRA_DADOS`); venv `%LOCALAPPDATA%\PortoVerde\venv` (`requirements.txt`); `pip` fora do venv ≠.
- Ordem: `obter_pbf.py` (Geofabrik→edifícios+rede) → `obter_lidar.py` (DGT, `DGT_USER/DGT_PASS` no `.env` global) → `rede300.py` («300») → `copa.py` (nDSM, folhas más) → `arvores.py` → `vista3.py` («3») → `copa500.py` («30») → `numeros.py` (tabela em `docs/regra_303030_numeros.md`) → `populacao.py` (GHS-POP calibrado ao Censos 2021) → `mapa_png.py` (máscaras em `regra_303030/layers/`) → `mapa_unico.py` (`dados/regra.js`).
- Folha LiDAR má = datas MDS/MDT >30 d **e** >2 % nDSM<−1 m disperso; mancha negativa contínua ≥10 000 px = água, não erro.
- Serralves e espaços vedados contam como parque (decisão do utilizador, 2026-11-17). Validação (2026-11-18): 150 edifícios lidos na ortofoto DGT por IA, sem o utilizador; ver `docs/regra_303030_validacao.md`.
- Atribuição ODbL (OSM) obrigatória na fonte do tema. Testes: `pytest regra_303030/tests` (venv) + `python mapa_unico/tests/pw_regra.py`.

## Atlas das árvores (`/arvores/`; `arvores_atlas/`)
Página própria (réplica adaptada de «A forest in the grid», Barcelona), à parte do mapa único (pedido do utilizador, 2026-12-02). **Desenho final (2026-12-03, aprovado: «avança»): vista única, sem scroll de narrativa**, painel à esquerda e mapa (canvas ou tabela HTML) sempre visível à direita. **Só 2 níveis**: barra do site + `.menu2` (`assets/css/menu2.css`) com 9 vistas à vista (a vista «Árvores» saiu a 2026-12-03, pedido do utilizador: o total já está no canto do mapa; o atlas abre em Espécies), nomes de 1 palavra (Espécies, Idades, Sombra, Calor, Plantar, Freguesias, Escolas, Classificadas, Casos); cada vista = 1 `.parte` com 1 `.passo` no `template.html` (`data-id` = âncora `#sombra`); «Fontes e método» = botão pequeno no rodapé do painel (9.ª secção, fora do menu). **Sem ícones de copa, sem fotos, sem pontos/«Seguinte», sem selectores sobre o mapa, sem a ideia das «pragas»** (pedidos do utilizador, 2026-12-03). **Mapa da vista Espécies colorido por género (sem filtro; pedido do utilizador, 2026-12-03).** **Género, espécie e «Invasoras» = um só filtro** na vista Espécies (pesquisa + réguas dos 8 géneros + atalhos de 8 espécies), com ficha automática (freguesia dominante, % junto a rua, % ≤10 anos vs total; calculada no JS); idade na vista Idades (histograma); a tira «Filtros» sob o menu mostra os activos; valem em todas as vistas de mapa. Os 3 achados (antes na vista Árvores) saem do Python (`ach_*`, `nov_max_*`) e estão em Espécies, Idades e Freguesias. Leigo, termos explicados; ruas OSM esbatidas. Tipografia = gramática «folha» (`docs/template-pagina.md`; **regra para toda a página nova de dados/mapa**): IBM Plex Sans (títulos 700 e interface), IBM Plex Serif (texto; itálico só em nomes científicos e na 2.ª parte do título, a verde, em `<em>`), IBM Plex Mono (rótulos), `hyphens:none`; fontes vêm de `moldura.js` com `data-menu="barra"`; nunca Schibsted/Literata fora das páginas de leitura; filetes de 1 px, cantos rectos, palco `#E9EEEE`. Sem prancha de plantações/abates nem abrigos (sem séries temporais). `saida/extras.json` (`gerar_extras.py`, junto em `gerar_arvores.juntar_extras`) alimenta a tabela de Freguesias (copa LiDAR, árvores novas 0-10 anos), a vista Escolas (escolas/hospitais a 50 m; raio escolha nossa; OSM incompleto nas creches) e a lista de casos (`/casos/<slug>/`); a análise 30-20-10 (família sem fonte, não calculada) ficou nos dados, sem vista. Rede prioritária do Plano (fig. 68, p. 129) e ruas arborizáveis: só figura, a CMP não publica geometria; **não desenhar** (traçar a figura = inventar geometria). Entrada do site (`index.html`): figura e cartão «Árvores» alimentados por `_data/inicio_arvores.json` e `assets/images/inicio/mapa-arvores.png` (`gerar_inicio_arvores.py`; se a gravação directa falhar, `PV_SAIDA=<scratchpad>` e `cp`).
- **Vista «Calor» (2026-12-04, pedido do utilizador: «ideia 4 mas e as arvores privadas»):** temperatura de superfície de verão (Landsat 8/9, mediana Jun-Set 2019-2025, GEE só raster) × copa LiDAR em células de 90 m, copa repartida em «parques e ruas» (parques + ruas OSM a 7 m) e «fora de parques e ruas» (não separa privado de público). `python arvores_atlas/obter_lst.py` (Python do sistema, tem `ee`) → `dados/lst_verao.tif`; `gerar_calor.py` (venv) → `saida/calor.json`. Mostrar sempre «por zona, não por rua» e «associação, não prova»; copa fora de parques e ruas ≈ sem efeito depois de descontar o edificado.
- **Vista «Plantar» (2026-12-04, pedido do utilizador: «analisa o documento pk tb menciona nomes de ruas»):** as 18 ruas que o texto do Plano nomeia (p. 117 e cap. 6, ruas-protótipo) com a copa e o calor de hoje; nomes do texto, geometria do OSM por nome exacto (`gerar_plano.py` → `saida/plano.json`; precisa do `S:\`); a fig. 68 continua sem desenhar. O Plano diz «troços» sem os delimitar: mede-se a rua inteira, dizê-lo sempre. Menu = 9 vistas (`--n:3`).
- **Fotos nas fichas das classificadas (2026-12-04, pedido do utilizador; «uma foto por árvore»):** Mapillary (CC BY-SA 4.0, `MAPILLARY_TOKEN`), `python -X utf8 arvores_atlas/obter_fotos.py` (Python do sistema) → `arvores/fotos/<id>.jpg` + `saida/fotos.json`; critério 8-25 m e ≤ 15° (com 4-30 m e 30° só ~metade mostrava a árvore). 2 camadas (a 2.ª, 4-30 m e ≤ 30°, marcada «aprox» na ficha): 139 de 238 têm foto, 66 certas; crédito na ficha e nas Fontes. Rever uma amostra a olho antes de gravar.
- Fluxo: `python arvores_atlas/gerar_dados.py` (venv; descarrega CSV CMP e ruas Overpass se faltarem; ~40 s) → `python arvores_atlas/gerar_arvores.py` → `arvores/index.html` (nunca editar à mão; números do texto saem de `{{chave}}` em `template.html`). Testes: `pytest arvores_atlas/tests` (venv) + `python arvores_atlas/tests/pw_atlas.py` (Playwright em `file://`: filtros, 8 vistas, Fontes, 375 px e 1440 px).
- Dados CMP (1 Out 2026): 71 622 árvores no concelho; só **classe de idade** (não há ano de plantação); sem freguesia nem rua (junção espacial). Plano de Arborização (CMP 2025, Downloads) só com números de 2021 e árvores de rua; **nunca somar nem comparar directamente** com o inventário (`docs` do tema na memória `project_tema_arvores`). Sem meta de 15 %/espécie no Plano.
- Invasoras: anexo II do DL 92/2019 (só as sem asterisco; `INVASORAS_DL92` em `gerar_dados.py`; 13 nomes, 3 553 árvores). Eucalipto-comum: o Plano chama-lhe invasora mas não consta do anexo (2019); não contar. Autóctone/alóctone: sem fonte, não classificar. Lei 25/2023 (lida no DR, 2026-12-02) só mexe nos peixes: plantas inalteradas. Ruas com árvore: 7 m → 15,3 %, 10 m → 30,8 %, 15 m → 43,4 % (`PV_RAIO_RUA`); escolher o raio pelo resultado do Plano seria afinar ao alvo.

## Validação
- Script alterado → no mínimo `python -m py_compile <script>.py`.
- Scripts GEE dependem de autenticação: `ee.Initialize()` a falhar não é bug do código.
- Mapas HTML gerados têm de abrir no browser e mostrar as layers.

## Entrada e artigos (`_posts/`)
Criação de artigos: skill `porto-verde-posts`. **Lista `/artigos/` (maquete A «Índice»):** `artigos/index.html` + `assets/css/artigos.css` + `assets/js/artigos.js`; o filtro usa o campo `tema:` de cada artigo (chave `temas:` no front matter da página; artigo sem tema aparece na lista mas sem filtro). Nunca editar `index.html` para juntar artigos (lista `site.posts` sozinho).
- **Entrada (`index.html`, maquete P2b «Palco e régua»):** estilo `assets/css/inicio.css` (tudo sob `.inicio`), comportamento `assets/js/inicio.js`, imagens `assets/images/inicio/`; temas e fontes no front matter; contagens só de Liquid/dados. Rede dos autocarros: `python gerar_inicio.py` → `_data/inicio_autocarros.json` (lê `Mobilidade/autocarros.html` e `analise.html`; `gerar_autocarros.py` e `gerar_analise.py` chamam-no sozinhos no fim quando gravam a página publicada; `test_inicio.py` acusa dados velhos). Mapas de fundo: `gerar_inicio_mapas.py` (só do repo, água do OSM; difere ~2 % dos PNG publicados, gerar para outra pasta e comparar antes de substituir).

## Regras de código
- Grayscale: `np.mean(array[:,:,:3], axis=2)`, **nunca** `PIL .convert('L')`.
- Pontos de treino: SÓ coordenadas dadas pelo utilizador; nunca gerar.
- Mapas: cores fortes, basemaps visíveis; vídeo MP4 (não GIF); texto via PIL (não cv2) por causa dos acentos; proporções corrigidas com cos(latitude).
- `.db` é gerado por `compilar_dados.py` e gitignored — não commitar.

## Operações em dados geoespaciais
- **GeoJSON >50 linhas ou substituição de blocos:** NUNCA editar inline com Edit/Write → script Python descartável que lê a fonte, transforma e escreve; apagá-lo depois.
- **GEE:** só classificação raster (NDVI, uso do solo pixel-a-pixel). **Proibido gerar ou derivar polígonos de parques com GEE.**
- **Cálculos só dentro do concelho (2026-11-18, pedido do utilizador):** totais, percentagens, hectares e população contam só o que está dentro do Porto (CAOP 2025, `dtmn` 1312); as imagens podem passar o limite, esbatidas. Fonte que passa o limite (OSM, Land cover 1979) → recortar ao CAOP antes de somar (`edificios.dentro_do_porto`, `cobertura_1979.recortar_ao_porto`). O contexto de vizinhança (copa a 500 m em volta de um edifício de fronteira) pode ir além do limite, é medição e não contagem.
- **Antes de juntar um polígono:** existe no PDM? Senão, OSM. Nunca inventar nem aproximar geometrias.

## Lições aprendidas
- **Componente global novo (barra, rodapé, fonte) → ver TODOS os tipos de página antes de dar por feito (2026-12-03):** pus a barra na entrada, que já era o menu (cartões) e ficou repetida; o utilizador teve de pedir para a tirar. Tipos: entrada, mapa único, atlas, folhas (casos, Mobilidade, artigos), texto (Sobre, artigo, caso, ficha 50 Espaços).
- **Mapa de pontos com categoria (género, espécie, idade) → colorir por categoria por defeito (2026-12-03):** o atlas mostrava tudo a verde na vista Espécies; o utilizador: «não pensaste em colorir o mapa?». Verde único só como fundo ou quando há filtro.
- **Método do Histórico mudou → grep do artigo (2026-11-18):** o artigo `_posts/2026-03-21-mudanca-verde-porto-1947-2025.md` e a animação repetem números do Histórico e do Sentinel-2; ao mudar `ndvi_historico.py` ou `porto_stats.py`, `Grep` dos valores antigos em `_posts/` e `animacao/` e corrigir (o artigo ficou com a queda artificial 45→30 %). Cálculos só do concelho, nunca do rectângulo do mapa.
- **Verificar consumidores antes de alterar dados** — ao editar `parques_porto.geojson` ou outra fonte partilhada, grep por todos os que a referenciam e actualizar em cadeia.
- Lições técnicas antigas (OBIA 1947, Overpass): fim de `docs/estrutura.md`.
- **Nunca inventar referências** — verificar sempre online autores, anos e títulos antes de citar.
- **Artigos com textos enviados a entidades (caso Aurifícia):** nunca publicar o original nem dados pessoais/referências de notificações; `docs/artigos-textos-entidades.md`.
- **Detalhe (50 Espaços, fichas/fotos, mapa único, moldura, design/identidade visual, artigos, PDF da habitação) → `docs/licoes.md`; ler antes de mexer nesses temas.**

## Modelo dos subagentes (pedido do utilizador: poupar custo)
Ao despachar, **`model` explícito em cada chamada** (por herança, os `general-purpose` saem todos em Sonnet):
- `haiku`: inventariar ficheiros ou estudos, verificar online se um documento existe/está acessível, triar pastas («online ou não»), explorar páginas, localizar fotos candidatas, contar ou comparar listas.
- `sonnet`: pesquisa com raciocínio (ordenamento, PDM, biodiversidade, fichas GAMP), síntese e redacção, decisão de classificação com critério (ex.: ciclo dos PGRH).
- Nunca Haiku para citar autores, anos ou referências (§«Nunca inventar referências»). Lote de Haiku com erros → repetir em `sonnet` e anotar aqui o tipo de tarefa.

## Higiene do repositório
- Regras base (`.gitignore`, scripts one-off, binários, `.bak`): ver global.
- **`.gitignore` deste projecto, adicional:** `*.db`, `*.npy`, `*.npz`, `*.mp4` (dados GEE + animações).
- **`requirements.txt`** — manter actualizado.

## Jekyll — comandos essenciais
Skill `/jekyll`. Config específica: `url: https://portoverde.pt`, `baseurl: ""`; imagens via `{{ site.baseurl }}/assets/...`.
- **`exclude` do `_config.yml` casa por prefixo (2026-11-14):** `Mobilidade/analise` escondeu `Mobilidade/analise.html` (404 com o build «built»). Pasta com o mesmo começo que uma página → escrever `"pasta/*"`. Página nova → abrir o URL real, nunca dar por publicada só com o build verde.

## Fluxo rápido de regeneração
`acessibilidade/regenerar_html.py` e `regenerar_conversao_html.py` regeneram os HTML em ~2 s a partir dos PNGs em cache; detalhe em `docs/fluxo-rapido-regeneracao.md`.

**Dados inline, nunca `fetch()`:** GeoJSON embutidos nos HTML gerados (`fetch()` falha em `file://`, onde os mapas se abrem). Fonte partilhada alterada → regenerar todos os HTML que a consomem.

## Chat «Perguntar» (apagado)
Página `chat/`, código do Worker e infra-estrutura na Cloudflare (Worker, AI Search, Turnstile) apagados; já não há `chat/` neste repo. Registo e motivo: `Fontes\Habitacao\CLAUDE.md`. Não voltar a propor um chat sem decisão do utilizador.

## Mobilidade (`Mobilidade/`)
Autocarros e atropelamentos: método, geração, `.gitignore`, modo «Agora», Análise, Propostas → `docs/mobilidade.md` (ler antes de mexer em `Mobilidade/`). `dashboard_atropelamentos.html` publicado ≠ gerador `mapa_dashboard.py`: não regenerar sem comparar.

## Horrores e sucessos (`/casos/` = mapa autónomo gerado por `mapa_unico.py`; lista `/casos/lista/`)
Regras, esquema e fluxo → `docs/horrores.md` (ler antes de mexer). Nunca editar `mapa_unico/dados/casos.js` à mão; rascunhos só em `docs/horrores/rascunhos/` (gitignored).

## 50 Espaços (`/50espacos/`)
Campanha da Campo Aberto (111 espaços, 50 seleccionados). Regras completas, pipeline e fases: `docs/regras-50espacos.md`. Essenciais:
- Nunca editar `_espacos/**` à mão (gerado por `espacos_pipeline/gerar.py`).
- Só se publica texto com `revisto: true`; o utilizador revê antes.
- Sem dados pessoais: nenhum nome de pessoa singular nem contacto; instituições sim. `docs/50espacos/dossiers/` é gitignored.
- Não existe ranking dos 50.
