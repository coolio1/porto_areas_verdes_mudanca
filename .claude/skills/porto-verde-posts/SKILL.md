---
name: porto-verde-posts
description: Protocolo de Porto Verde para criar artigos (_posts/). Usar ao adicionar/editar artigos do site.
---

## Artigos (`_posts/`) — protocolo de criação

### Passos obrigatórios

1. **Assets primeiro**, antes de escrever o Markdown:
   - Imagens → `assets/images/<slug>-<descricao>.jpg`
   - PDFs → `assets/pdfs/<nome>-<ano>.pdf`
   - Áudio >25 MB (limite GitHub Pages) → **nunca no repositório**; alojar externamente (link directo ou `<audio src="...">`).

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
   - Legenda de imagem: linha em itálico imediatamente após o `![]()`.

4. **Índice automático** — `index.html` e `artigos/index.html` listam `site.posts` sozinhos. **Nunca editar `index.html`** para adicionar artigos.

5. **Commit** — assets e `.md` no mesmo commit. Publicação: só o utilizador (ver «Construção do PDF», `publicar`).

### Regras de formatação

- `##` secções principais, `###` subsecções.
- Espaçamento antes de títulos = CSS (`_layouts/default.html`: `article h2 { margin-top: 2.5rem }`). **Não usar `&nbsp;`**.
- Enumerações dentro de secções: listas com `-`.
- Emails `[addr](mailto:addr)`; URLs externas `[texto](url)`.
- Referências bibliográficas no final, por ordem alfabética (artigos científicos).
- Datas Jekyll: `{% include data-pt.html d=… %}` (`%B` dá o mês em inglês e minúscula).

## Artigos científicos com «nota completa» em PDF

### Texto e fontes
- **Resultado de /research que alimenta um artigo** → propor logo a integração substantiva (secção nova por conclusão principal, incluindo o que falhou e o que é só promessa), não só correcções e uma linha; mostrar o texto ao utilizador antes de gravar.
- **Cada número do texto novo**: fonte lida (excerto confirmado) ou ressalva no texto («segundo a imprensa», «só vista em resumo», «working paper sem revisão por pares»). Conferir **o que a medida é** antes de a nomear (o «zonamento de 2018» que baixou 8 % era a restrição ao AL por bairro, não zonamento de construção).
- **Cada `[n]` do texto novo** conferido contra a lista de referências.
- **Texto-fonte da nota sem instruções soltas**: procurar «a acrescentar», «a substituir», «TODO» antes de construir o PDF.
- **Título, descrição (front matter) e capa do PDF** dizem o mesmo; mudar o título não muda o nome do ficheiro do post (o endereço mantém-se).

### Tipografia e língua, no texto-fonte (post e nota inteiros, não só as Conclusões)
- Espaço duro (U+00A0) entre número e `%`, `€`, `p.p.`, `mil`, `milhões`.
- Mês em maiúscula (Novembro, «Nov» abreviado) em datas do layout e no texto.
- Células das tabelas a começar por maiúscula.
- Números de *working papers* («2024-40») em `<span style="white-space:nowrap">`.
- Toda a percentagem diz **de quê** («os preços das casas subiram 68,2 % em Lisboa», nunca «a subida de 68,2 %» sem objecto). Idem siglas (expandir na 1.ª ocorrência: AL, IMI, FMI, PDM, NRAS…), moedas (francos suíços, não só CHF) e «média», «estudo», «efeito» (com antecedente).
- **Antes de dar um artigo por pronto: `python -X utf8 ~/.claude/scripts/texto_sem_referente.py <post.md> <nota.md>`**; corrigir os candidatos reais (o post é para leigos: siglas que a nota dispensa definem-se aqui).

### Construção do PDF (pandoc + Chromium, `mkpdf.py`)
- **Motor = Edge instalado** (`mkpdf.py` e `template-nota/build.py`; `PW_CHROME` sobrepõe).
- **Scripts de construção (`mkpdf.py`, `nota.css`, `nota.md`, `conclusoes.py`, `gen_include.py`) no scratchpad perdem-se com a sessão** → guardá-los em sítio durável logo no início (repositório público: decidir com o utilizador a pasta e o `exclude` do Jekyll).
- Versão nova = nome novo (`nota_vNN.pdf`); copiar para `assets/pdfs/<slug>-nota-completa-<ano>.pdf`.
- **Nunca correr o script de publicação (`publicar`)**: dar ao utilizador o comando `! python ~/.claude/scripts/publicar.py porto-verde --permitir <pdf>` e confirmar depois o hash no site.
- **Estrutura do PDF**: capa → Síntese (caixa `conclusoes.py`) → índice → «1 Síntese científica» → nota. `mkpdf.py` lê a síntese científica **do post** (`sintese_cientifica()`, única fonte; texto novo = editar o post e reconstruir). Introdução e Recomendações saem do PDF; as suas nuances vão para a síntese. Secção cortada → conferir as referências que só ela citava (ficam órfãs). Frase solta de «Anexo» → texto corrido (sem notas de rodapé de página no Chromium).
- `NPAG` (n.º de páginas da capa) escrito à mão = páginas finais: actualizar ao acrescentar secções; reconstruir duas vezes.
- **Não substituir os ids automáticos dos títulos** (`{#id}`): o CSS usa-os (`#referências`, `#recomendações`; o PDF encolheu de 57 para 32 páginas). Âncoras do índice: `<span id="secN"></span>` dentro do título.
- Índice clicável (`<a href="#secN">` por entrada), número em coluna própria (`.tn`), título com recuo; títulos de nível 2 numerados levam ponto («1. Introdução»). O índice tem de caber numa página (`.toc li` 10 pt).
- Referências em 2 colunas: recuo da lista para números de 3 algarismos (`padding-left:2.7em`); com menos, o 1.º dígito fica cortado («33.» em vez de «233.»).
- **Página da Síntese com altura fixa (`.conc`, 296,5 mm, `overflow:hidden`)**: texto a mais corta a última linha **sem erro** → depois de mexer em `conclusoes.py`, ver a página 2 em PNG a 110 dpi (última linha antes do bloco verde).
- Páginas inteiras deixam 0,5 mm branco em baixo: `box-shadow` verde em `.capa/.conc/.sintese`.
- **Verificar sempre, renderizando as páginas** (`pymupdf` → PNG: capa, índice, páginas com tabelas, última das referências): n.º de páginas, nenhuma quase vazia, nenhuma linha a acabar em hífen fora de URLs, nenhum `%` separado do número, sequência das referências sem cortes.

### Antes de dar um artigo por pronto
- **Números de estudos**: rever **todas** as linhas da tabela e da caixa (`conclusoes.py`) contra `nota.md`, com revisor `opus` que cita a linha da nota (post e caixa já citaram valores que a nota não tinha); caixa e nota partilham `conclusoes.py` → corrigir aí e reconstruir o PDF.
- **Invocar o skill `revisao-leitor`** (texto para visitante leigo; protocolo completo lá) + `texto_sem_referente.py`. Específico do site:
  - O post (≈ 3 mil palavras, mais o texto do bloco `_includes/conclusoes-habitacao.html`, que vem de `conclusoes.py` e se regenera com `gen_include.py`) = 1 revisor; a nota = 3 (`dividir --max 55000`). O PDF reconstrói-se depois de juntar e passa os verificadores (hífens, `%`, páginas).
  - Sem linguagem do processo no texto: «essenciais», «lidas só em resumo», «ronda», «corrida», «descoberta», «achados», «gate». Dizer «só vimos o resumo do estudo», «ficou por pesquisar».
  - Aviso de IA e voz do artigo concordam (primeira pessoa do plural vs «não reflecte a opinião do autor»); o bloco do topo não afirma o que o corpo nega (ex.: «tectos de renda: não funciona» vs «efeito não claro») → comparar o bloco com o corpo ao rever.
- Depois de o utilizador publicar: **confirmar no site real** (texto e PDF) antes de dizer que está corrigido; se ele citar texto antigo, comparar local com site e dizer que ainda não foi publicado.
- **Análise com dados próprios** (adaptado do `peer-review` do catálogo aitmpl, etapas 3 e 4): `revisao-leitor` só vê a linguagem e `/research` só os factos; o método dos números calculados aqui ninguém o revê. Antes de publicar, responder por escrito, no commit ou na nota ao utilizador:
  1. **Comparabilidade:** as imagens ou camadas comparadas têm a mesma resolução, época do ano, sensor e cobertura de nuvens? Se não, dizer qual a correcção.
  2. **Incerteza:** cada número tem erro, intervalo ou limite (não só «sobe» ou «desce»)? A tendência resiste a mudar o período inicial e final?
  3. **Pressupostos do método** (ex.: 2SFCA: raio, população por célula; tendências: autocorrelação) cumprem-se, ou ficam declarados como limitação?
  4. **Exploratório ou confirmatório:** quantas variantes se tentaram antes de escolher esta? Contá-las no texto se mais de uma.
  5. **Reprodução:** dados, versões e script estão numa pasta que o repo publica ou referencia?

  Resposta «não sei» a qualquer ponto = limitação escrita no artigo, nunca omitida.
