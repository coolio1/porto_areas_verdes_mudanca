# API da App no VPS (Ubuntu/Debian)

Pré-requisitos: registo DNS `api.portoverde.pt` → IP do VPS (tipo A) já propagado; Python 3.10+; acesso SSH por chave. O VPS tem 1 GB e partilha-o com a recolha dos autocarros: vigiar a memória no primeiro filtro de caras (`journalctl -u pv-api`, `free -m`); swap de 1 GB (`/swapfile`, em `/etc/fstab`) já criado no VPS em 2026-12-09.

1. Como root no VPS:
   ```
   apt install -y python3-venv caddy libxcb1 libgl1 libglib2.0-0t64
   adduser --system --group pvapi
   mkdir -p /opt/pvapi /var/lib/pvapi && chown pvapi:pvapi /var/lib/pvapi
   ```
2. Do PC (a partir de `App/`; sem `dados/`, `tests/`, `_teste_ia/`, `prototipo/`):
   `scp -r api requirements.txt root@<ip>:/opt/pvapi/` e `scp deploy/pv-api.service root@<ip>:/etc/systemd/system/` e `scp deploy/Caddyfile root@<ip>:/etc/caddy/Caddyfile`
3. Dependências no VPS (só as de execução; `playwright` e `pytest` não):
   ```
   python3 -m venv /opt/pvapi/venv
   /opt/pvapi/venv/bin/pip install fastapi uvicorn python-multipart pillow httpx python-dotenv opencv-python-headless rapidocr-onnxruntime
   chown -R pvapi:pvapi /opt/pvapi
   ```
4. Segredos: criar `/etc/pvapi.env` (`chmod 600`, dono `root`) com linhas `NOME=valor` para `ADMIN_TOKEN` (o do `.env` global do PC), `AZURE_MAI_ENDPOINT`, `AZURE_MAI_KEY`, `AZURE_MAI_DEPLOYMENT`, `OPENROUTER_API_KEY`. Escrever no VPS à mão, nunca no repo nem em chat.
5. Arrancar: `systemctl daemon-reload && systemctl enable --now pv-api && systemctl restart caddy`.
6. Verificar: `curl -s https://api.portoverde.pt/api/contributos` devolve JSON; cabeçalho CORS: `curl -sI -H "Origin: https://portoverde.pt" https://api.portoverde.pt/api/contributos` mostra `access-control-allow-origin`. Pedido a `/api/admin/fila` sem `x-admin` tem de recusar.
7. Cópias: a API guarda 7 em `/var/lib/pvapi/copias/`; trazer para o PC com `python trazer_copias.py root@<ip>`, em `Workflows/Backups` do PC (corre sozinho na Semanal, passo «Copias Porto Verde», de 7 em 7 dias) (destino por defeito `~/Dados/porto_verde_copias`, fora do OneDrive).
8. Só depois de 6 passar: copiar `web/` para `imagina/` no repo do site e publicar.
