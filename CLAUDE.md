# GEE Porto — Espaços Verdes e Uso do Solo

**Plano (MUST, único): ler `Obsidian\Nuno\Claude\Porto Verde\Porto Verde Plano.md` no início da sessão; actualizá-lo (e o campo `revisto`) a cada marco, no mesmo passo; ≤80 linhas; nunca criar outro plano.**

## Credenciais
- Chaves só no `.env` global: `GEE_PROJECT` (nunca hardcoded; asset paths em f-strings), `CARTO_BASEMAPS_KEY`, `DGT_USER`, `DGT_PASS`; `load_dotenv` em `GEE/server.py` e em cada gerador. Sem `.env` no projecto (se existir, sobrepõe).
- `CARTO_BASEMAPS_KEY`: sem chave, os mosaicos CARTO saem com marca de água «API KEY REQUIRED». `carto.py` (`aplicar_chave`/`com_chave`) junta `?key=` aos URLs `basemaps.cartocdn.com`; **todo o gerador de mapa (também os novos) chama `aplicar_chave(html)` antes de gravar**.

## Estrutura do projecto
Raiz = site Jekyll/GitHub Pages; detalhe em `Obsidian\Claude\Porto Verde\docs\estrutura.md`.
- **`mapa_unico/` = página única dos mapas (5 temas em separadores)**. Páginas antigas = redirects (`mapa_unico/gerar_stubs.py`): `mapa/` (Sentinel-2 2016-2025), `ndvi_historico/` (Landsat 1947-2024), `interiores/` (verde privado), `1947/` (classificação ortofoto), `animacao/`, `atropelamentos/` (dashboard + DB), `acessibilidade/` (pipeline 2SFCA + conversão).
- `layers/`, `layers_historico/`: layers partilhados na raiz. `docs/`: planos e specs (fora do Jekyll).
- `escolas/` = página `/escolas/` (polidesportivos descobertos de 8 escolas e 9 ringues municipais em camadas separadas, área a 15 min a pé e população; fora do menu); `gerar_escolas.py` + `modelo.tpl.html`, venv e dados de `regra_303030/`.
- `App/` = PWA de sugestões de melhoria da via pública ; regras em `App/CLAUDE.md`.
- `assets/js/moldura.js` (menu, abas da Mobilidade, rodapé: única fonte), `nav.py` (atalho que devolve a etiqueta `<script>`), `assets/css/porto-verde.css`, `check_leaflet_init.py`.

## Estilo único do site (2026-12-03, pedido do utilizador)
- Só IBM Plex; mesa `#E6EDEB` + folha `#FAFAF7`; «Porto Verde» na barra = logótipo, nunca texto; letra 11,5/13/15/17 px, nenhum tamanho intermédio; tinta `#10212C` → `docs/template-pagina.md` §«Estilo único do site» (**ler antes de mexer em CSS ou páginas**).

## Navegação entre páginas
- Barra «Herbário» igual em TODAS as páginas (excepto a entrada, sem barra; pedido do utilizador, 2026-12-03); `.menu2` = 1 por página, nunca 3.º nível; menu, abas, rodapé só em `moldura.js`; rodapé «Porto Verde», nunca o nome pessoal. Componente global novo → ver TODOS os tipos de página (entrada, mapa único, atlas, folhas, texto) antes de dar por feito. Detalhe: `docs/navegacao.md`, `docs/template-pagina.md`.

## Regras de organização
- **Cada script gera o seu HTML**; nunca editar HTML gerado à mão.
- **Layers na raiz, não na pasta do script:** `layers/` (partilhada por `mapa/` e `interiores/`: o verde privado subtrai-se da mesma classificação Sentinel-2), `layers_historico/` (de `ndvi_historico/`). Excepção: `1947/layers/` (só de `1947/`).
- Ficheiros de teste/debug nunca nas pastas de layers; scripts obsoletos apagam-se (git e disco sincronizados).
- **`_config.yml` exclude** inclui: `*.py`, docs, .claude, .superpowers, `__pycache__/`, `*.bak`, `*.npy`, `*.npz`.
- **Dados inline, nunca `fetch()`:** GeoJSON embutidos nos HTML gerados (`fetch()` falha em `file://`, onde os mapas se abrem).
- **Fonte partilhada alterada** (`parques_porto.geojson`, …) → antes, `Grep` de todos os consumidores; depois, actualizar em cadeia e regenerar todos os HTML que a consomem.
- `.gitignore` adicional deste projecto: `*.db`, `*.npy`, `*.npz`, `*.mp4` (dados GEE + animações). `.db` é gerado por `compilar_dados.py`; não commitar.

## Camadas de verde e regeneração
- 3 camadas mutuamente exclusivas; hierarquia parques > verde pago > verde privado; alterar parques → regenerar as outras. Polígonos de parques só do PDM ou OSM. Definições (critérios PDM/Sentinel-2/estradas): `docs/pipeline-verde-privado.md` §Camadas.
- Alterar parques → apagar os PNGs em cache dependentes, correr `acessibilidade_verde.py`, depois regenerar o verde privado: lista exacta de PNGs e comandos em `docs/fluxo-rapido-regeneracao.md` e `docs/pipeline-verde-privado.md` (**ler antes de alterar parques**).

## Regra 3-30-300 (`regra_303030/`; tema `regra` do mapa único)
- Serralves e espaços vedados contam como parque (decisão do utilizador, 2026-11-17). Atribuição ODbL (OSM) obrigatória na fonte do tema. Dados em `S:\3 30 300\dados`; `pip` fora do venv ≠. Pipeline, LiDAR, validação, testes: `regra_303030/CLAUDE.md` (**ler antes de mexer**).

## Atlas das árvores (`/arvores/`; `arvores_atlas/`)
- Página própria, à parte do mapa único (pedido do utilizador, 2026-12-02); desenho, dados, Calor, Plantar, fotos: `arvores_atlas/CLAUDE.md` (**ler antes de mexer**). `arvores/index.html` nunca à mão.
- NUNCA: somar/comparar o Plano de Arborização com o inventário CMP; desenhar a rede prioritária ou ruas arborizáveis (a CMP não publica geometria); classificar autóctone/alóctone (sem fonte); contar eucalipto-comum como invasora (fora do anexo II do DL 92/2019).

## Validação
- Mapas HTML gerados têm de abrir no browser e mostrar as layers; `ee.Initialize()` a falhar (autenticação) não é bug do código.

## Entrada e artigos (`_posts/`)
- Criação de artigos: skill `porto-verde-posts`.
- Entrada, lista `/artigos/`, rede dos autocarros e mapas de fundo (ficheiros, geradores, maquetes P2b/A «Índice»): `docs/licoes.md` §«Entrada e artigos» (**ler antes de mexer**); `test_inicio.py` acusa dados velhos.
- **Método do Histórico mudou** (`ndvi_historico.py`, `porto_stats.py`) → `Grep` dos valores antigos em `_posts/` e `animacao/` e corrigir (o artigo `_posts/2026-03-21-mudanca-verde-porto-1947-2025.md` e a animação repetem números do Histórico e do Sentinel-2).
- **Nunca inventar referências**: verificar online autores, anos e títulos antes de citar.
- **Artigos com textos enviados a entidades (caso Aurifícia):** nunca publicar o original nem dados pessoais/referências de notificações; `docs/artigos-textos-entidades.md`.

## Regras de código
- Grayscale: `np.mean(array[:,:,:3], axis=2)`, **nunca** `PIL .convert('L')`.
- Pontos de treino: SÓ coordenadas dadas pelo utilizador; nunca gerar.
- Mapas: cores fortes, basemaps visíveis; vídeo MP4 (não GIF); texto via PIL (não cv2) por causa dos acentos; proporções corrigidas com cos(latitude).

## Operações em dados geoespaciais
- **GeoJSON >50 linhas ou substituição de blocos:** NUNCA editar inline com Edit/Write → script Python descartável que lê a fonte, transforma e escreve; apagá-lo depois.
- **GEE:** só classificação raster (NDVI, uso do solo pixel-a-pixel). **Proibido gerar ou derivar polígonos de parques com GEE** (buffers Sentinel/Landsat proibidos como geometria).
- **Antes de juntar um polígono:** existe no PDM? Senão, OSM. Nunca inventar nem aproximar geometrias.
- **Cálculos só dentro do concelho (2026-11-18, pedido do utilizador):** totais, percentagens, hectares e população contam só o que está dentro do Porto (CAOP 2025, `dtmn` 1312), nunca o rectângulo do mapa; as imagens podem passar o limite, esbatidas. Fonte que passa o limite (OSM, Land cover 1979) → recortar ao CAOP antes de somar (`edificios.dentro_do_porto`, `cobertura_1979.recortar_ao_porto`). Contexto de vizinhança (copa a 500 m em volta de um edifício de fronteira) pode ir além do limite: é medição, não contagem. **População por edifício junto ao limite:** `populacao_edificios.csv` entrega a célula GHS-POP inteira aos edifícios do Porto, incluindo gente do concelho vizinho; em cálculos de proximidade aplicar `parte_do_porto` (`escolas/gerar_escolas.py`; ~1200 hab, 2026-12-31).

## Lições — onde estão
- Detalhe (50 Espaços, fichas/fotos, mapa único, moldura, design/identidade visual, artigos, PDF da habitação) → `docs/licoes.md`; **ler antes de mexer nesses temas**.
- Lições técnicas antigas (OBIA 1947, Overpass): fim de `Obsidian\Claude\Porto Verde\docs\estrutura.md`.

## Modelo dos subagentes (pedido do utilizador: poupar custo)
- Nunca Haiku para citar autores, anos ou referências; lote de Haiku com erros → repetir em `sonnet`. Tarefas por modelo: memory/feedback_modelo_subagentes.md.

## Jekyll
Skill `/jekyll` (config, `exclude` casa por prefixo → `"pasta/*"`, abrir o URL real antes de dar por publicada).

## Chat «Perguntar» (apagado)
Não voltar a propor um chat sem decisão do utilizador. Registo e motivo: `Fontes\Habitacao\CLAUDE.md`; memory/project_chat_habitacao_descontinuado.md.

## Mobilidade (`Mobilidade/`)
Autocarros e atropelamentos: método, geração, `.gitignore`, modo «Agora», Análise, Propostas → `docs/mobilidade.md` (ler antes de mexer em `Mobilidade/`). `dashboard_atropelamentos.html` publicado ≠ gerador `mapa_dashboard.py`: não regenerar sem comparar.

## Horrores e sucessos (`/casos/` = mapa autónomo gerado por `mapa_unico.py`; lista `/casos/lista/`)
Regras, esquema e fluxo → `docs/horrores.md` (ler antes de mexer). Nunca editar `mapa_unico/dados/casos.js` à mão; rascunhos só em `docs/horrores/rascunhos/` (gitignored).

## 50 Espaços (`/50espacos/`)
Campanha da Campo Aberto (111 espaços, 50 seleccionados). Regras completas, pipeline e fases: `docs/regras-50espacos.md`. Essenciais:
- Nunca editar `_espacos/**` à mão (gerado por `espacos_pipeline/gerar.py`).
- Só se publica texto com `revisto: true`; o utilizador revê antes (excepção de 2026-12-21: as 111 fichas melhoradas por Opus e verificadas saíram sem leitura prévia, ver `docs/regras-50espacos.md`).
- Sem dados pessoais: nenhum nome de pessoa singular nem contacto; instituições sim. `docs/50espacos/dossiers/` é gitignored.
- Não existe ranking dos 50.
