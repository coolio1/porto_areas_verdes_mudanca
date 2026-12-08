# App — sugestões de melhoria da via pública (Porto)

Estado (2026-12-07): entrevista de arranque fechada, nada construído. Decisões e estudos: memória `project_app_sugestoes_arranque.md` (**ler antes de mexer**).

- **PWA** no site Porto Verde (não app de loja); código-fonte em `App/`, publicado em `sugerir/` (evita colisão `App/` vs `app/` no Windows); repositório do Porto Verde. Nome: «Porto Verde». Só o concelho do Porto (CAOP 1312) no arranque.
- Pedido = foto + local (GPS ou pino) + voz ou texto + tipo (sugerido pela IA, 1 toque) + problema/ideia. Anónimo, limite por dispositivo.
- **Um só vocabulário de tipos** com os casos «Horrores e sucessos» (`casos_pipeline/modelo.py` `GRUPOS`); lixo e higiene ficam fora.
- **Privacidade (MUST):** o mapa só mostra a imagem esbatida (caras e matrículas), sem EXIF; original apagado em poucos dias; dúvidas do filtro → fila de revisão. Sem operador legal confirmado (associação), não abrir ao público.
- Redesenho com IA: rótulo «gerado por IA»; travão duplo (por pessoa e tecto mensal 5–10 €); sem ele a App sai igual (plano B). Modelo (decisão 2026-12-08, teste cego): MAI-Image-2.7-Flash (Azure Foundry, ≈0,02 USD) primeiro, NB2 (OpenRouter, 0,068 USD) de reserva quando o MAI recusa ou falha; Lite plano B de custo. Prompts por tipo = `_teste_ia/prompts_tipos.py` `TIPOS`.
- Não envia nada a entidades; dados abertos sem fotos originais. E-mails: nunca sem aprovação.
- Chaves só no `.env` global; nunca no código. API no VPS Hetzner (partilhado com a recolha de autocarros).
- Fases: beta fechado 4 semanas → abertura 8 semanas → revisão aos 6 meses; sem uso → congelar o mapa como arquivo estático.
- Protótipo HTML (375 e 1440 px) antes de gravar; testes Playwright em localhost com API simulada (câmara, GPS e service worker não funcionam em `file://`). A regra «dados inline» vale só para os mapas estáticos.
- Estilo = «Estilo único do site» do `CLAUDE.md` da raiz.
- Paleta dos 5 grupos do mapa (decisão 2026-12-08, daltonismo): Estar ocre #A8742A, Outro #74858F; excepção deliberada a «sem tintas quentes», só como cor de categoria.
