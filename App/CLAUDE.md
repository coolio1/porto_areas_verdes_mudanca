# App — sugestões de melhoria da via pública (Porto)

Estado (2026-12-08): MVP a funcionar em localhost (API + PWA, sem redesenho IA, sem voz do servidor, sem filtro de caras/matrículas: desfoque total provisório). Entrevista de arranque fechada. Decisões e estudos: memória `project_app_sugestoes_arranque.md` (**ler antes de mexer**).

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
- **Código (2026-12-08):** `api/app.py` (FastAPI+SQLite+Pillow; limites HMAC por dispositivo, Porto = `api/porto.geojson` CAOP 1312, originais apagados aos 3 dias, `dados/` gitignored), `web/` (PWA: `index.html`, `sw.js`, ficheiro de instalação; fonte única, não gerada), `prototipo/` (maqueta, não é a App), `tests/` (`test_api.py` pytest; `pw_app.py` ponta a ponta no Edge). Venv fora do OneDrive: `%LOCALAPPDATA%\PortoVerde\venv_app` (`requirements.txt`). Correr a partir de `App/`: `venv_app\Scripts\python.exe -m uvicorn api.app:app --port 8800` (serve a PWA em `/`).
- **Por fazer antes de abrir:** desfoque só de caras/matrículas (spike VPS), operador legal confirmado, URL/DNS da API (meta `pv-api` em `web/index.html`), cópia `web/` → `sugerir/` (Jekyll exclui `App/*`), redesenho IA atrás de `REDESENHO` (prompts em `_teste_ia/prompts_tipos.py`), rua por geocodificação, tarefa de limpeza dos originais.
