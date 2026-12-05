---
name: porto-verde-posts
description: Protocolo de Porto Verde para criar artigos (_posts/). Usar ao adicionar/editar artigos do site.
---

## Artigos (`_posts/`) — protocolo de criação

### Passos obrigatórios

1. **Assets primeiro** — copiar para as pastas correctas antes de escrever o Markdown:
   - Imagens → `assets/images/<slug>-<descricao>.jpg`
   - PDFs → `assets/pdfs/<nome>-<ano>.pdf`
   - Áudio → **nunca no repositório** se >25 MB (limite GitHub Pages); alojar externamente e usar link directo ou `<audio src="...">`.

2. **Criar `_posts/YYYY-MM-DD-slug.md`** com front matter obrigatório:
   ```yaml
   ---
   layout: post
   title: "Título em PT-PT"
   description: "Descrição de 1-2 frases para SEO e card do índice."
   date: YYYY-MM-DD
   tema: auri | dados | hab | deb     # filtro de /artigos/; tema novo = acrescentar a `temas:` em artigos/index.html
   image: /assets/images/<ficheiro>.jpg
   tags: [tag1, tag2, ...]
   ---
   ```

3. **Links internos** — sempre com prefixo `{{ site.baseurl }}/`:
   - Imagens: `![alt]({{ site.baseurl }}/assets/images/ficheiro.jpg)`
   - PDFs: `[texto]({{ site.baseurl }}/assets/pdfs/ficheiro.pdf)`
   - Legendas de imagem: linha em itálico imediatamente após o `![]()`.

4. **Índice automático** — o `index.html` usa `{% for post in site.posts %}` e lista todos os posts automaticamente. **Nunca editar `index.html`** para adicionar artigos.

5. **Commit e push** — incluir assets e ficheiro `.md` no mesmo commit.

### Regras de formatação

- `##` para secções principais, `###` para subsecções.
- Espaçamento antes de títulos gerido pelo CSS (`_layouts/default.html`): `article h2 { margin-top: 2.5rem }`. **Não usar `&nbsp;`**.
- Listas com bullet points (`-`) para enumerações dentro de secções.
- Emails como `[addr](mailto:addr)`; URLs externas como `[texto](url)`.
- Referências bibliográficas no final, ordenadas alfabeticamente (em artigos científicos).
- Acentuação PT-PT correcta em todo o texto.

## Artigos científicos com «nota completa» em PDF (aprendido em 2026-11-07, post habitação)

### Texto e fontes
- **Resultado de /research que alimenta um artigo:** propor logo a integração substantiva (secção nova por conclusão principal, incluindo o que falhou e o que é só promessa), não só correcções e uma linha; mostrar o texto ao utilizador antes de gravar. O utilizador reagiu a uma 1.ª proposta curta («depois de tanta investigação só mudas isso?»).
- **Cada número do texto novo** tem de ter fonte lida (excerto confirmado) ou levar a ressalva no texto («segundo a imprensa», «só vista em resumo», «working paper sem revisão por pares»). Conferir **o que a medida é** antes de a nomear (o «zonamento de 2018» que baixou 8 % era a restrição ao AL por bairro, não zonamento de construção).
- **Texto-fonte da nota sem instruções soltas:** procurar «a acrescentar», «a substituir», «TODO» antes de construir o PDF (a tabela 4.1 e a página 41 saíram partidas por isto).
- **Título, descrição (front matter) e capa do PDF** dizem o mesmo; mudar o título não muda o nome do ficheiro do post (o endereço mantém-se).

### Construção do PDF (pandoc + Chromium, `mkpdf.py`)
- **Motor = Edge (2026-12-05):** `mkpdf.py` e `template-nota/build.py` usam o Edge instalado por defeito (`PW_CHROME` sobrepõe); ensaio com a nota da habitação: 113 páginas, texto e pixéis iguais ao headless shell, que foi reciclado (278 MB).
- Versão nova = nome novo (`nota_vNN.pdf`); copiar para `assets/pdfs/<slug>-nota-completa-<ano>.pdf`. **Nunca correr o script de publicação (`publicar`)**: dar ao utilizador o comando `! python ~/.claude/scripts/publicar.py porto-verde --permitir <pdf>` e confirmar depois o hash no site.
- Ao acrescentar secções, actualizar o número de páginas da capa (`NPAG`, escrito à mão).
- **Não substituir os ids automáticos dos títulos** (`{#id}`): o CSS usa-os (`#referências`, `#recomendações`) e o PDF encolheu de 57 para 32 páginas. Para âncoras do índice usar `<span id="secN"></span>` dentro do título.
- Índice clicável (`<a href="#secN">` por entrada), número numa coluna própria (`.tn`) e título com recuo; títulos de nível 2 numerados levam ponto («1. Introdução»).
- Referências em 2 colunas: o recuo da lista tem de caber números de 3 algarismos (`padding-left:2.7em`); com menos, o 1.º dígito fica cortado («33.» em vez de «233.»).
- **Tipografia e língua, no texto-fonte (2026-11-07; o utilizador teve de repetir três vezes):** espaço duro (U+00A0) entre número e `%`, `€`, `p.p.`, `mil`, `milhões` em **todo** o texto do post e da nota (não só no bloco Conclusões); mês em maiúscula (Novembro, e «Nov» abreviado) em datas do layout e no texto; células das tabelas a começar por maiúscula; números de *working papers* («2024-40») em `<span style="white-space:nowrap">`; toda a percentagem diz **de quê** («os preços das casas subiram 68,2 % em Lisboa», nunca «a subida de 68,2 %» sem objecto); o mesmo vale para siglas (expandir na 1.ª ocorrência: AL, IMI, FMI, PDM, NRAS…), moedas (francos suíços, não só CHF) e «média», «estudo», «efeito» (com antecedente). **Antes de dar um artigo por pronto, correr `python -X utf8 ~/.claude/scripts/texto_sem_referente.py <post.md> <nota.md>`** e corrigir os candidatos reais (o post é para leigos: siglas que a nota dispensa têm de ser definidas aqui). Datas Jekyll: `{% include data-pt.html d=… %}` (`%B` dá o mês em inglês e minúscula).
- **Os scripts de construção do PDF (`mkpdf.py`, `nota.css`, `nota.md`, `conclusoes.py`, `gen_include.py`) vivem no scratchpad e perdem-se com a sessão:** guardá-los num sítio durável logo no início (o repositório é público; decidir com o utilizador a pasta e o `exclude` do Jekyll).
- **Estrutura do PDF (2026-11-15):** capa → Síntese (caixa `conclusoes.py`) → índice → «1 Síntese científica» → nota. `mkpdf.py` lê a síntese científica **do post** (`sintese_cientifica()`, única fonte; texto novo = editar o post e reconstruir). Introdução e Recomendações saem do PDF e as suas nuances vão para a síntese; secção cortada → conferir as referências que só ela citava (ficam órfãs). Frase solta de «Anexo» → texto corrido (sem notas de rodapé de página no Chromium).
- **A página da Síntese tem altura fixa (`.conc`, 296,5 mm, `overflow:hidden`):** texto a mais corta a última linha **sem erro**; depois de mexer em `conclusoes.py`, ver a página 2 em PNG a 110 dpi (última linha antes do bloco verde). Páginas inteiras deixam 0,5 mm branco em baixo: `box-shadow` verde em `.capa/.conc/.sintese`. O índice tem de caber numa página (`.toc li` 10 pt); `NPAG` = páginas finais, reconstruir duas vezes.
- **Cada `[n]` do texto novo** conferido contra a lista de referências: a nota tinha o `[138]` errado para «dormidas» e só o revisor Opus o apanhou.
- **Verificar sempre, renderizando as páginas** (`pymupdf` → PNG, ver capa, índice, páginas com tabelas e a última das referências): n.º de páginas, nenhuma quase vazia, nenhuma linha a acabar em hífen fora de URLs, nenhum `%` separado do número, sequência das referências sem cortes.

### Antes de dar um artigo por pronto (2026-11-07: o utilizador achou falhas novas em 5 leituras seguidas)
- **Números de estudos (2026-11-14):** post e caixa (`conclusoes.py`) citavam «7,9 %» (*Help to Buy*) e «T3 17 a 26 %» (Auckland) que a nota não tem (a nota dá 4,5–6,4 % e 23 %). Antes de publicar, rever **todas** as linhas da tabela e da caixa contra `nota.md`, com revisor `opus` que cita linha da nota; a caixa e a nota partilham `conclusoes.py`, por isso corrigir aí e reconstruir o PDF.
O texto é para um visitante leigo; quem o escreve não vê o jargão do processo (ex.: «as restantes essenciais foram lidas só em resumo» chegou ao PDF público). **Invocar o skill `revisao-leitor`** (protocolo completo: glossário, revisores leigos independentes em ciclo, aplicação em fases sem mudar factos, verificação das inconsistências na fonte, `comparar` como prova), mais `texto_sem_referente.py`. Aqui acrescenta-se só o específico do site:
- O post (≈ 3 mil palavras, mais o texto do bloco `_includes/conclusoes-habitacao.html`, que vem de `conclusoes.py` e se regenera com `gen_include.py`) é 1 revisor; a nota é 3 (`dividir --max 55000`). O PDF reconstrói-se depois de juntar e passa os verificadores (hífens, `%`, páginas).
- Depois de o utilizador publicar, **confirmar no site real** (texto e PDF) antes de dizer que está corrigido; se ele citar texto antigo, comparar local com site e dizer que ainda não foi publicado.
- Texto para leitores não leva linguagem do processo: «essenciais», «lidas só em resumo», «ronda», «corrida», «descoberta», «achados», «gate». Dizer «só vimos o resumo do estudo», «ficou por pesquisar».
- **Análise com dados próprios (2026-12-05; adaptado do `peer-review` do catálogo aitmpl, etapas 3 e 4):** o `revisao-leitor` só vê a linguagem e o `/research` só os factos; o método dos números calculados aqui não o revê ninguém (o artigo da vegetação foi corrigido em Novembro de 2026 por não haver tendência detectável). Antes de publicar um artigo com análise própria, responder por escrito, no commit ou na nota ao utilizador:
  1. **Comparabilidade:** as imagens ou camadas comparadas têm a mesma resolução, época do ano, sensor e cobertura de nuvens? Se não, dizer qual a correcção.
  2. **Incerteza:** cada número tem erro, intervalo ou limite (não só «sobe» ou «desce»)? A tendência resiste a mudar o período inicial e final?
  3. **Pressupostos do método** (ex.: 2SFCA: raio, população por célula; tendências: autocorrelação) cumprem-se, ou ficam declarados como limitação?
  4. **Exploratório ou confirmatório:** quantas variantes se tentaram antes de escolher esta? Contá-las no texto se mais de uma.
  5. **Reprodução:** dados, versões e script estão numa pasta que o repo publica ou referencia?
  Resposta «não sei» a qualquer ponto = limitação escrita no artigo, nunca omitida.
- O aviso de IA e a voz do artigo têm de concordar (primeira pessoa do plural vs «não reflecte a opinião do autor»), e o bloco do topo não pode afirmar o que o corpo nega (ex.: «tectos de renda: não funciona» vs «efeito não claro»): comparar o bloco com o corpo ao rever.
