"""API da App «Porto Verde» (contributos de melhoria da via pública).

Uso (a partir de App/): <venv_app>\\Scripts\\python.exe -m uvicorn api.app:app --port 8800
Dados em App/dados/ (gitignored): app.db, orig/ (originais, apagados ao fim de ORIG_DIAS), pub/ (imagem pública), segredo.txt.
Imagem pública = sem EXIF e com filtro de caras/matrículas ligado por defeito (PV_FILTRO_CARAS=0 = desfoque total)
(api/privacidade.py, YuNet; recall parcial, por isso as fotos novas
ficam numa fila de revisão (PV_REVISAO, ADMIN_TOKEN) até serem aprovadas).
"""
from contextlib import asynccontextmanager
import asyncio, hashlib, hmac, io, json, secrets, sqlite3, threading, time
from functools import lru_cache
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from api import avaliacao, geocod, ia, privacidade, prompts_ia

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = Path(__import__("os").environ.get("APP_DADOS", RAIZ / "dados"))
(DADOS / "orig").mkdir(parents=True, exist_ok=True)
(DADOS / "pub").mkdir(parents=True, exist_ok=True)
(DADOS / "ia").mkdir(parents=True, exist_ok=True)

ORIG_DIAS = 3
MAX_BYTES = 8 * 1024 * 1024
LIM_HORA, LIM_DIA = 5, 12
REVISAO = __import__("os").environ.get("PV_REVISAO", "1") != "0"  # novas fotos só aparecem depois de revistas
ADMIN_TOKEN = __import__("os").environ.get("ADMIN_TOKEN", "")  # sem ele, os pontos de revisão ficam desligados
IA_PRIVADAS_DIAS = 7
IA_TECTO_USD = float(__import__('os').environ.get('IA_TECTO_USD', '8'))  # tecto mensal do redesenho (travão)
IA_TECTO_DIA = IA_TECTO_USD / 8  # tecto diário global: ninguém esgota o mês num dia
CUSTO_RESERVA = 0.13  # o pior caso de um pedido (2 gerações + 2 avaliações), não o valor típico
_SEM_IMG = threading.BoundedSemaphore(2)  # no máximo 2 imagens a tratar ao mesmo tempo (VPS de 1 GB)
_SEM_IA = threading.BoundedSemaphore(2)  # no máximo 2 redesenhos em simultâneo (cada um prende uma thread até minutos)
# Vocabulário de tipos (ids = protótipo; fonte única futura: casos_pipeline/modelo.py GRUPOS)
TIPOS = {"p": {"estreito", "semaforo", "faltapass", "obstaculo", "semrampa", "semabrigo", "velocidade"},
         "i": {"arvores", "ciclovia", "bus", "largo", "bancos", "passadeira", "outroi", "sinais", "carros", "esplanada", "chuva", "pergola", "alcorques", "pilaretes", "rebaixamento", "bicicletas", "abrigo", "velas", "floreiras", "trepadeiras", "granito", "luzes", "ilha", "almofadas", "zonacalma", "pedonal", "escolar", "recreio", "mesasjogo", "empena", "permeavel", "corrimao", "escadarampa", "nebulizador", "eletrico", "viarelvada", "ribeira", "mercado", "arcada", "luzesuspensas", "mural"}}
PORTO = json.loads((AQUI / "porto.geojson").read_text(encoding="utf-8"))["coordinates"][0]


def _dentro(anel: list, lat: float, lng: float) -> bool:
    dentro = False
    j = len(anel) - 1
    for i in range(len(anel)):
        xi, yi = anel[i]; xj, yj = anel[j]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def dentro_do_porto(lat: float, lng: float) -> bool:
    """Ponto no polígono do concelho (CAOP 2025, dtmn 1312, simplificado a ~20 m)."""
    return _dentro(PORTO, lat, lng)


AMP = json.loads((AQUI / "amp.json").read_text(encoding="utf-8"))  # CAOP 2025, 17 concelhos da Área Metropolitana do Porto, ~30 m


def concelho_de(lat: float, lng: float) -> str | None:
    """Nome do concelho da AMP onde cai o ponto, ou None se estiver fora da Área Metropolitana."""
    for c in AMP:
        if any(_dentro(anel, lat, lng) for anel in c["p"]):
            return c["n"]
    return None


FREGUESIAS = json.loads((AQUI / "freguesias.json").read_text(encoding="utf-8"))  # CAOP 2025, 7 freguesias, ~20 m


def freguesia_de(lat: float, lng: float) -> str | None:
    for f in FREGUESIAS:
        if any(_dentro(anel, lat, lng) for anel in f["p"]):
            return f["n"]
    return None


def segredo() -> bytes:
    f = DADOS / "segredo.txt"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


def _ip(req: Request) -> str:
    """IP do cliente; em IPv6 agrupa-se por /64 (um atacante tem um /64 inteiro: sem isto cada endereço seria um IP novo)."""
    ip = req.client.host if req.client else "?"
    if ":" in ip:
        try:
            import ipaddress
            ip = str(ipaddress.ip_network(f"{ip}/64", strict=False))
        except ValueError:
            pass
    return ip


def dispositivo(req: Request) -> str:
    """Identificador de limites: HMAC com segredo diário de IP+UA; não é guardado em claro nem entre dias."""
    ip = _ip(req)
    dia = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    msg = f"{dia}|{ip}|{req.headers.get('user-agent', '')}".encode()
    return hmac.new(segredo(), msg, hashlib.sha256).hexdigest()[:24]


def dispositivo_ip(req: Request) -> str:
    """Só IP (sem User-Agent, que se muda à vontade): para limites que não podem contornar-se com outro cabeçalho."""
    ip = _ip(req)
    dia = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return hmac.new(segredo(), f"ip|{dia}|{ip}".encode(), hashlib.sha256).hexdigest()[:24]


def ligar() -> sqlite3.Connection:
    c = sqlite3.connect(DADOS / "app.db")
    c.row_factory = sqlite3.Row
    c.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS contributos(
      id INTEGER PRIMARY KEY, criado INTEGER NOT NULL, lat REAL NOT NULL, lng REAL NOT NULL,
      pol TEXT NOT NULL CHECK(pol IN('p','i')), tipo TEXT NOT NULL, texto TEXT NOT NULL,
      estado TEXT NOT NULL DEFAULT 'publicado' CHECK(estado IN('publicado','oculto','retirado')),
      apoios INTEGER NOT NULL DEFAULT 0, token_hash TEXT NOT NULL, disp TEXT NOT NULL, orig TEXT);
    CREATE TABLE IF NOT EXISTS acoes(disp TEXT NOT NULL, tipo TEXT NOT NULL, alvo INTEGER, quando INTEGER NOT NULL);
    CREATE INDEX IF NOT EXISTS acoes_a ON acoes(disp, tipo, quando);
    CREATE INDEX IF NOT EXISTS acoes_b ON acoes(tipo, alvo);
    CREATE TABLE IF NOT EXISTS ia_gasto(quando INTEGER NOT NULL, usd REAL NOT NULL, forn TEXT NOT NULL, contributo INTEGER);
    CREATE TABLE IF NOT EXISTS denuncias(id INTEGER PRIMARY KEY, contributo INTEGER NOT NULL, motivo TEXT NOT NULL, quando INTEGER NOT NULL);
    """)
    if "revisto" not in [r[1] for r in c.execute("PRAGMA table_info(contributos)")]:
        c.execute("ALTER TABLE contributos ADD COLUMN revisto INTEGER NOT NULL DEFAULT 1")  # 0 = na fila de revisão
        c.commit()
    if "rua" not in [r[1] for r in c.execute("PRAGMA table_info(contributos)")]:
        c.execute("ALTER TABLE contributos ADD COLUMN rua TEXT")
        c.commit()
    if "ia" not in [r[1] for r in c.execute("PRAGMA table_info(contributos)")]:
        c.execute("ALTER TABLE contributos ADD COLUMN ia INTEGER")  # redesenho público: NULL = não há, 0 = na fila de revisão, 1 = no mapa
        c.commit()
    if "aviso" not in [r[1] for r in c.execute("PRAGMA table_info(contributos)")]:
        c.execute("ALTER TABLE contributos ADD COLUMN aviso TEXT")  # defeitos que a avaliação automática viu no redesenho
        c.commit()
    return c


def limpar_originais(c: sqlite3.Connection | None = None) -> int:
    """Apaga originais com mais de ORIG_DIAS (retenção); devolve quantos."""
    fechar = c is None
    c = c or ligar()
    n = 0
    for r in c.execute("SELECT id, orig FROM contributos WHERE orig IS NOT NULL AND criado < ?", (int(time.time()) - ORIG_DIAS * 86400,)).fetchall():
        (DADOS / "orig" / r["orig"]).unlink(missing_ok=True)
        c.execute("UPDATE contributos SET orig=NULL WHERE id=?", (r["id"],)); n += 1
    c.commit()
    if fechar:
        c.close()
    corte = time.time() - IA_PRIVADAS_DIAS * 86400
    for f in (DADOS / "ia").glob("*.jpg"):  # imagens privadas do autor (redesenho e «antes» do cartão): 7 dias chegam para as guardar
        if f.stat().st_mtime < corte:
            f.unlink(missing_ok=True)
    return n


def limpar_acoes() -> None:
    """As acções (limites) só interessam 2 dias: guardá-las para sempre cresce a tabela e deixa o IP recuperável por força bruta."""
    c = ligar()
    try:
        c.execute("DELETE FROM acoes WHERE quando<?", (int(time.time()) - 2 * 86400,))
        c.commit()
    finally:
        c.close()


def copiar_seguranca(c: sqlite3.Connection | None = None, manter: int = 7) -> Path | None:
    """Uma cópia consistente da base de dados por dia em dados/copias/ (API de backup do SQLite); guarda as últimas `manter`.
    Fora do servidor, copiar dados/copias/ (e pub/) é tarefa do alojamento."""
    destino = DADOS / "copias"; destino.mkdir(exist_ok=True)
    f = destino / f"app-{datetime.now(timezone.utc):%Y%m%d}.db"
    if f.exists():
        return None
    fechar = c is None
    c = c or ligar()
    try:
        d = sqlite3.connect(f); c.backup(d); d.close()
    finally:
        if fechar:
            c.close()
    for velha in sorted(destino.glob("app-*.db"))[:-manter]:
        velha.unlink()
    return f


def tratar_imagem(dados: bytes) -> tuple[Image.Image, bytes]:
    """Devolve (imagem pública sem EXIF, original reencodado sem EXIF). Falha se não for uma imagem válida."""
    if not _SEM_IMG.acquire(blocking=False):
        raise HTTPException(503, "Servidor ocupado; tente daqui a pouco")
    try:
        return _tratar_imagem(dados)
    finally:
        _SEM_IMG.release()


def _tratar_imagem(dados: bytes) -> tuple[Image.Image, bytes]:
    try:
        im = Image.open(io.BytesIO(dados), formats=["JPEG", "PNG", "WEBP"])  # só descodificadores comuns (TIFF, EPS, PSD… têm historial de falhas)
        # medido antes de descodificar: um JPEG pequeno pode ter dezenas de megapíxeis. O JPEG reduz-se ao descodificar (draft);
        # os outros formatos descodificam inteiros (RGBA de 25 MP = 100 MB num VPS de 1 GB), por isso o tecto é menor.
        limite_mp = 25_000_000 if im.format == "JPEG" else 12_000_000
        grande = im.width * im.height > limite_mp
        if not grande:
            im.draft("RGB", (2560, 2560)); im.load()
    except Exception:
        raise HTTPException(415, "Ficheiro não é uma imagem válida (use JPEG, PNG ou WebP)")
    if grande:
        raise HTTPException(413, "Imagem demasiado grande (JPEG até 25 megapíxeis; PNG e WebP até 12)")
    try:
        im = ImageOps.exif_transpose(im).convert("RGB")
    except Exception:
        raise HTTPException(415, "Ficheiro não é uma imagem válida")
    im.info.clear()  # comentário JPEG, texto PNG… sobrevivem ao reencode e iam ao mapa e aos fornecedores
    orig = io.BytesIO(); im.save(orig, "JPEG", quality=90)  # reencode: sem EXIF
    if __import__("os").environ.get("PV_FILTRO_CARAS", "1") != "0":
        pub, _info = privacidade.esbater(im)  # YuNet + OCR estrito; falha do filtro → desfoque total
    else:  # interruptor de segurança: desfoque total
        im.thumbnail((800, 800))
        pub = im.filter(ImageFilter.GaussianBlur(max(6, im.width // 60)))
    return pub, orig.getvalue()


def limite(c, disp: str, tipo: str, hora: int, dia: int):
    agora = int(time.time())
    h = c.execute("SELECT COUNT(*) FROM acoes WHERE disp=? AND tipo=? AND quando>?", (disp, tipo, agora - 3600)).fetchone()[0]
    d = c.execute("SELECT COUNT(*) FROM acoes WHERE disp=? AND tipo=? AND quando>?", (disp, tipo, agora - 86400)).fetchone()[0]
    if h >= hora or d >= dia:
        raise HTTPException(429, "Demasiados pedidos deste dispositivo; tente mais tarde")


@lru_cache(maxsize=8192)
def _freg(lat: float, lng: float):
    return freguesia_de(lat, lng)


@lru_cache(maxsize=8192)
def _conc(lat: float, lng: float):
    return concelho_de(lat, lng)


def publico(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "criado": r["criado"], "lat": r["lat"], "lng": r["lng"], "pol": r["pol"], "tipo": r["tipo"],
            "texto": r["texto"], "rua": r["rua"], "freg": _freg(r["lat"], r["lng"]), "conc": _conc(r["lat"], r["lng"]), "apoios": r["apoios"], "foto": f"/fotos/{r['id']}.jpg",
            "ia": f"/ia-pub/{r['id']}.jpg" if r["ia"] == 1 else None}


@asynccontextmanager
async def vida(_):
    async def ciclo():  # retenção dos originais cumprida mesmo sem reinícios
        while True:
            await asyncio.sleep(6 * 3600)
            await asyncio.to_thread(limpar_originais)
            await asyncio.to_thread(copiar_seguranca)
            await asyncio.to_thread(limpar_acoes)
    limpar_originais()
    copiar_seguranca()
    limpar_acoes()
    tarefa = asyncio.create_task(ciclo())
    yield
    tarefa.cancel()


app = FastAPI(title="Porto Verde · contributos", docs_url=None, redoc_url=None, openapi_url=None, lifespan=vida)
# A PWA (portoverde.pt/imagina/) fala com a API noutro subdomínio: CORS só para as origens do site.
app.add_middleware(CORSMiddleware, allow_origins=__import__("os").environ.get("PV_ORIGENS", "https://portoverde.pt,https://www.portoverde.pt").split(","),
                   allow_methods=["GET", "POST"], allow_headers=["x-admin", "x-token", "content-type"])


@app.get("/api/contributos")
def listar():
    c = ligar()
    try:
        return [publico(r) for r in c.execute("SELECT * FROM contributos WHERE estado='publicado' AND revisto=1 ORDER BY criado DESC LIMIT 2000")]
    finally:
        c.close()


@app.post("/api/contributos", status_code=201)
async def criar(req: Request, foto: UploadFile = File(...), lat: float = Form(...), lng: float = Form(...),
                pol: str = Form(...), tipo: str = Form(...), texto: str = Form(...)):
    if pol not in TIPOS or tipo not in TIPOS[pol]:
        raise HTTPException(422, "Tipo inválido")
    texto = " ".join(texto.split())
    if not 3 <= len(texto) <= 500:
        raise HTTPException(422, "O texto deve ter entre 3 e 500 caracteres")
    if not concelho_de(lat, lng):
        raise HTTPException(422, "Só aceitamos contributos dentro da Área Metropolitana do Porto")
    dados = await foto.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise HTTPException(413, "Foto demasiado grande (máximo 8 MB)")
    c = ligar()
    try:
        disp = dispositivo(req)
        limite(c, disp, "criar", LIM_HORA, LIM_DIA)
        ip = dispositivo_ip(req)
        limite(c, ip, "criar_ip", 30, 80)  # tecto por IP: outro User-Agent não dá limites novos
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (ip, "criar_ip", 0, int(time.time())))
        c.commit()
        pub, orig = await asyncio.to_thread(tratar_imagem, dados)
        token = secrets.token_urlsafe(16)
        rua = await asyncio.to_thread(geocod.rua, lat, lng)
        cur = c.execute("INSERT INTO contributos(criado,lat,lng,pol,tipo,texto,token_hash,disp,revisto,rua) VALUES(?,?,?,?,?,?,?,?,?,?)",
                        (int(time.time()), round(lat, 5), round(lng, 5), pol, tipo, texto, hashlib.sha256(token.encode()).hexdigest(), disp,
                         0 if REVISAO else 1, rua))
        i = cur.lastrowid
        pub.save(DADOS / "pub" / f"{i}.jpg", "JPEG", quality=80)
        (DADOS / "orig" / f"{i}.jpg").write_bytes(orig)
        c.execute("UPDATE contributos SET orig=? WHERE id=?", (f"{i}.jpg", i))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "criar", i, int(time.time())))
        c.commit()
        return {"id": i, "token": token}
    finally:
        c.close()


@app.post("/api/contributos/{i}/apoio")
def apoiar(i: int, req: Request):
    c = ligar()
    try:
        disp = dispositivo(req); ip = dispositivo_ip(req)
        c.execute("BEGIN IMMEDIATE")  # verificar e gravar numa só transacção: pedidos paralelos não passam todos
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado' AND revisto=1", (i,)).fetchone():
            raise HTTPException(404, "Não encontrado")
        if c.execute("SELECT 1 FROM acoes WHERE (disp=? AND tipo='apoio' AND alvo=?) OR (disp=? AND tipo='apoio_ip' AND alvo=?)", (disp, i, ip, i)).fetchone():
            raise HTTPException(409, "Já apoiou")  # também por IP: outro User-Agent não dá um apoio novo
        limite(c, disp, "apoio", 60, 200)
        limite(c, ip, "apoio_ip", 120, 600)  # tecto largo por IP (redes partilhadas)
        c.execute("UPDATE contributos SET apoios=apoios+1 WHERE id=?", (i,))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "apoio", i, int(time.time())))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (ip, "apoio_ip", i, int(time.time())))
        c.commit()
        return {"apoios": c.execute("SELECT apoios FROM contributos WHERE id=?", (i,)).fetchone()[0]}
    finally:
        c.close()


@app.post("/api/contributos/{i}/denuncia")
def denunciar(i: int, req: Request, motivo: str = Form(...)):
    c = ligar()
    try:
        disp = dispositivo_ip(req)
        limite(c, disp, "denuncia", 5, 10)
        if c.execute("SELECT 1 FROM acoes WHERE disp=? AND tipo='denuncia' AND alvo=?", (disp, i)).fetchone():
            return {"ok": True}  # já denunciou hoje: não conta duas vezes
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado' AND revisto=1", (i,)).fetchone():
            raise HTTPException(404, "Não encontrado")  # só se denuncia o que já está no mapa
        c.execute("INSERT INTO denuncias(contributo,motivo,quando) VALUES(?,?,?)", (i, motivo[:120], int(time.time())))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "denuncia", i, int(time.time())))
        # Pessoa/matrícula (privacidade): oculta já. Outros motivos: só a partir de 3 IP diferentes, para um só
        # pedido anónimo não esconder o mapa (revisão de segurança 2026-12-15); a revisão decide sempre.
        agora = int(time.time())
        distintos = c.execute("SELECT COUNT(DISTINCT disp) FROM acoes WHERE tipo='denuncia' AND alvo=? AND quando>?", (i, agora - 86400)).fetchone()[0]
        # ocultação imediata por privacidade, mas com tecto por hora: sem ele, poucos IP escondiam o mapa inteiro (ids sequenciais e públicos)
        pessoas_hora = c.execute("SELECT COUNT(*) FROM denuncias WHERE quando>? AND motivo LIKE 'Aparece uma pessoa%'", (agora - 3600,)).fetchone()[0]
        if (motivo.startswith("Aparece uma pessoa") and pessoas_hora <= 30) or distintos >= 3:
            c.execute("UPDATE contributos SET estado='oculto' WHERE id=? AND estado='publicado'", (i,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@app.post("/api/contributos/{i}/retirar")
def retirar(i: int, token: str = Form(...)):
    c = ligar()
    try:
        r = c.execute("SELECT token_hash FROM contributos WHERE id=?", (i,)).fetchone()
        if not r or not hmac.compare_digest(r["token_hash"], hashlib.sha256(token.encode()).hexdigest()):
            raise HTTPException(403, "Código inválido")
        c.execute("UPDATE contributos SET estado='retirado', orig=NULL, texto='', rua=NULL, lat=0, lng=0, aviso=NULL WHERE id=?", (i,))  # apagamento: nem texto nem local ficam
        (DADOS / "orig" / f"{i}.jpg").unlink(missing_ok=True)
        (DADOS / "pub" / f"{i}.jpg").unlink(missing_ok=True)
        (DADOS / "iapub" / f"{i}.jpg").unlink(missing_ok=True)
        for f in (DADOS / "ia").glob(f"{i}_*"):
            f.unlink(missing_ok=True)
        c.execute("UPDATE contributos SET ia=NULL WHERE id=?", (i,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


def _admin(req: Request):
    t = req.headers.get("x-admin", "")
    if not ADMIN_TOKEN or not hmac.compare_digest(t.encode(), ADMIN_TOKEN.encode()):
        raise HTTPException(403, "Sem acesso")


@app.post("/api/contributos/{i}/defeito-ia")
def defeito_ia(i: int, req: Request, token: str = Form(...), motivo: str = Form("")):
    """O autor assinala um defeito no redesenho: sai do mapa e vai para a fila de revisão (a regeneração é outro redesenho, com o limite diário)."""
    c = ligar()
    try:
        r = c.execute("SELECT token_hash, ia FROM contributos WHERE id=?", (i,)).fetchone()
        if not r or not hmac.compare_digest(r["token_hash"], hashlib.sha256(token.encode()).hexdigest()):
            raise HTTPException(403, "Código inválido")
        disp = dispositivo(req)
        limite(c, disp, "defeito", 5, 10)
        if r["ia"] is None:
            raise HTTPException(404, "Sem redesenho")
        c.execute("UPDATE contributos SET ia=0 WHERE id=?", (i,))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "defeito", i, int(time.time())))
        c.execute("INSERT INTO denuncias(contributo,motivo,quando) VALUES(?,?,?)", (i, ("IA: " + motivo)[:120], int(time.time())))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@app.get("/api/admin/metricas")
def metricas(req: Request):
    _admin(req)
    c = ligar()
    try:
        q = lambda sql, *a: c.execute(sql, a).fetchone()[0]
        d30 = int(time.time()) - 30 * 86400
        return {
            "contributos": q("SELECT COUNT(*) FROM contributos WHERE estado='publicado'"),
            "ultimos_30_dias": q("SELECT COUNT(*) FROM contributos WHERE criado>?", d30),
            "por_tipo": {r[0]: r[1] for r in c.execute("SELECT tipo, COUNT(*) FROM contributos WHERE estado='publicado' GROUP BY tipo")},
            "na_fila_revisao": q("SELECT COUNT(*) FROM contributos WHERE revisto=0 OR ia=0"),
            "apoios": q("SELECT COALESCE(SUM(apoios),0) FROM contributos WHERE estado='publicado'"),
            "redesenhos_30_dias": q("SELECT COUNT(*) FROM ia_gasto WHERE forn!='aval' AND quando>?", d30),
            "redesenhos_no_mapa": q("SELECT COUNT(*) FROM contributos WHERE ia=1"),
            "defeitos_ia_assinalados": q("SELECT COUNT(*) FROM denuncias WHERE motivo LIKE 'IA:%'"),
            "denuncias": q("SELECT COUNT(*) FROM denuncias WHERE motivo NOT LIKE 'IA:%'"),
            "gasto_ia_mes_usd": round(gasto_mes(c), 3),
        }
    finally:
        c.close()


@app.get("/api/admin/exportacao")
def exportacao(req: Request, mes: str = ""):
    """Dados abertos do mês (AAAA-MM; vazio = tudo), CC BY 4.0, sem fotos originais nem códigos."""
    _admin(req)
    c = ligar()
    try:
        sql, a = "SELECT * FROM contributos WHERE estado='publicado' AND revisto=1", []
        if mes:
            try:
                ini = datetime.strptime(mes, "%Y-%m").replace(tzinfo=timezone.utc)
            except ValueError:
                raise HTTPException(422, "Mês inválido (AAAA-MM)")
            fim = ini.replace(year=ini.year + (ini.month == 12), month=ini.month % 12 + 1)
            sql += " AND criado>=? AND criado<?"; a += [int(ini.timestamp()), int(fim.timestamp())]
        return {"licenca": "CC BY 4.0", "fonte": "Porto Verde", "contributos": [publico(r) for r in c.execute(sql + " ORDER BY id", a)]}
    finally:
        c.close()


@app.get("/api/admin/fila")
def fila(req: Request):
    _admin(req)
    c = ligar()
    try:
        fotos = [{"id": r["id"], "alvo": "foto", "texto": r["texto"], "foto": f"/api/admin/foto/{r['id']}.jpg"}
                 for r in c.execute("SELECT id, texto FROM contributos WHERE revisto=0 AND estado='publicado' ORDER BY criado")]
        ias = [{"id": r["id"], "alvo": "ia", "texto": "REDESENHO IA" + (" · DEFEITOS: " + r["aviso"] if r["aviso"] else "") + " · " + r["texto"], "foto": f"/api/admin/ia/{r['id']}.jpg"}
               for r in c.execute("SELECT id, texto, aviso FROM contributos WHERE ia=0 AND estado='publicado' ORDER BY criado")]
        denuncias = [{"id": r["id"], "alvo": "foto", "texto": "DENUNCIADO · " + r["texto"], "foto": f"/api/admin/foto/{r['id']}.jpg"}
                     for r in c.execute("SELECT id, texto FROM contributos WHERE estado='oculto' ORDER BY criado")]
        return fotos + ias + denuncias
    finally:
        c.close()


@app.get("/api/admin/foto/{i}.jpg")
def admin_foto(i: int, req: Request):
    _admin(req)
    f = DADOS / "pub" / f"{i}.jpg"
    if not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/admin/ia/{i}.jpg")
def admin_ia(i: int, req: Request):
    _admin(req)
    f = DADOS / "iapub" / f"{i}.jpg"
    if not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/admin/ia/{i}/{acao}")
def decidir_ia(i: int, acao: str, req: Request):
    _admin(req)
    if acao not in ("aprovar", "rejeitar"):
        raise HTTPException(404, "Acção desconhecida")
    c = ligar()
    try:
        if acao == "aprovar":
            c.execute("UPDATE contributos SET ia=1 WHERE id=? AND ia=0 AND estado='publicado'", (i,))
        else:
            c.execute("UPDATE contributos SET ia=NULL WHERE id=? AND ia=0", (i,))
            (DADOS / "iapub" / f"{i}.jpg").unlink(missing_ok=True)
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@app.get("/ia-pub/{i}.jpg")
def ia_publica(i: int):
    c = ligar()
    try:
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado' AND revisto=1 AND ia=1", (i,)).fetchone():
            raise HTTPException(404, "Não encontrada")
    finally:
        c.close()
    f = DADOS / "iapub" / f"{i}.jpg"
    if not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=600"})


@app.post("/api/admin/{i}/{acao}")
def decidir(i: int, acao: str, req: Request):
    _admin(req)
    if acao not in ("aprovar", "rejeitar"):
        raise HTTPException(404, "Acção desconhecida")
    c = ligar()
    try:
        if acao == "aprovar":
            c.execute("UPDATE contributos SET revisto=1, estado='publicado' WHERE id=? AND estado IN('publicado', 'oculto')", (i,))
        else:
            c.execute("UPDATE contributos SET estado='retirado', orig=NULL, texto='', rua=NULL, lat=0, lng=0, aviso=NULL WHERE id=?", (i,))
            (DADOS / "orig" / f"{i}.jpg").unlink(missing_ok=True)
            (DADOS / "pub" / f"{i}.jpg").unlink(missing_ok=True)
            (DADOS / "iapub" / f"{i}.jpg").unlink(missing_ok=True)
            for f in (DADOS / "ia").glob(f"{i}_*"):
                f.unlink(missing_ok=True)
            c.execute("UPDATE contributos SET ia=NULL WHERE id=?", (i,))
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@app.get("/fotos/{i}.jpg")
def foto_publica(i: int):
    c = ligar()
    try:
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado' AND revisto=1", (i,)).fetchone():
            raise HTTPException(404, "Não encontrada")
    finally:
        c.close()
    f = DADOS / "pub" / f"{i}.jpg"
    if not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


def gasto_mes(c) -> float:
    ini = int(datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0).timestamp())
    return c.execute("SELECT COALESCE(SUM(usd),0) FROM ia_gasto WHERE quando>=?", (ini,)).fetchone()[0]


def gasto_dia(c) -> float:
    return c.execute("SELECT COALESCE(SUM(usd),0) FROM ia_gasto WHERE quando>=?", (int(time.time()) - 86400,)).fetchone()[0]


def rotular_ia(im: Image.Image) -> Image.Image:
    """Grava «Gerado por IA» nos píxeis (rótulo que não se perde ao partilhar a imagem)."""
    im = im.convert("RGB"); im.info.clear()
    im.thumbnail((1024, 1024))
    d = ImageDraw.Draw(im, "RGBA")
    h = max(22, im.height // 28)
    d.rectangle([0, im.height - h, im.width, im.height], fill=(16, 33, 44, 215))
    try:
        fonte = ImageFont.truetype("arial.ttf", int(h * .6))
    except Exception:
        try:
            fonte = ImageFont.truetype("DejaVuSans.ttf", int(h * .6))  # Linux (VPS)
        except Exception:
            fonte = ImageFont.load_default(size=int(h * .6))
    d.text((10, im.height - h + h * .18), "GERADO POR IA · Porto Verde · ilustração, não projecto", fill=(250, 250, 247), font=fonte)
    return im


@app.get("/api/config")
def config():
    return {"redesenho": ia.configurado()}


def _para_fornecedor(orig: bytes) -> bytes:
    """O fornecedor de imagem é um terceiro (Microsoft ou Google via OpenRouter): nunca recebe o original, só a cópia com caras e matrículas cobertas.
    Se o detector falhar, não se envia nada."""
    try:
        im = Image.open(io.BytesIO(orig)); im.load()
        b = io.BytesIO(); privacidade.sanear_para_ia(im).save(b, "JPEG", quality=90)
        return b.getvalue()
    except Exception:
        raise HTTPException(503, "Não foi possível preparar a imagem com segurança. Tente mais tarde.")


def avaliar_redesenho(antes: bytes, im: Image.Image, pedido: str) -> dict:
    b = io.BytesIO(); im2 = im.convert("RGB"); im2.thumbnail((1280, 1280)); im2.save(b, "JPEG", quality=85)
    return avaliacao.avaliar(antes, b.getvalue(), pedido)


@app.post("/api/contributos/{i}/redesenho")
def redesenhar(i: int, req: Request, token: str = Form(...), focos: str = Form(""), nivel: str = Form("lig"), livre: str = Form("")):
    lista = [x for x in focos.split(",") if x]
    if len(lista) > 4 or (not lista and len(livre.strip()) < 3) or any(x not in prompts_ia.ID for x in lista) or nivel not in prompts_ia.NIVEL:
        raise HTTPException(422, "Escolha 1 ou 2 melhorias")
    livre = "".join(ch for ch in " ".join(livre.split()) if ch.isprintable() and ch not in '"{}<>')[:200]
    disp = ip = None; agora = 0; feito = True  # `feito=False` só depois da reserva do limite
    c = ligar()
    try:
        r = c.execute("SELECT token_hash, orig, estado, revisto FROM contributos WHERE id=?", (i,)).fetchone()
        if not r or not hmac.compare_digest(r["token_hash"], hashlib.sha256(token.encode()).hexdigest()):
            raise HTTPException(403, "Só quem enviou pode pedir o redesenho")
        if r["estado"] != "publicado" or not r["orig"] or not (DADOS / "orig" / r["orig"]).exists():
            raise HTTPException(410, "A foto original já foi apagada; o redesenho tem de ser pedido nos primeiros dias")
        if not ia.configurado():
            raise HTTPException(503, "Redesenho indisponível")
        disp = dispositivo(req); ip = dispositivo_ip(req)
        c.execute("BEGIN IMMEDIATE")  # contagem e reserva numa só transacção: pedidos simultâneos não passam todos o limite
        limite(c, disp, "redesenho", 2, 2)  # 2 por dispositivo e dia (a segunda é «outra visão»)
        limite(c, ip, "redesenho_ip", 20, 20)  # tecto por IP, largo para redes partilhadas
        if c.execute("SELECT COUNT(*) FROM acoes WHERE tipo='redesenho' AND alvo=?", (i,)).fetchone()[0] >= 3:
            raise HTTPException(429, "Este contributo já teve redesenhos suficientes")  # por contributo: rodar o User-Agent não dá mais
        if gasto_mes(c) + CUSTO_RESERVA > IA_TECTO_USD:
            raise HTTPException(503, "Atingimos o limite deste mês para redesenhos. Volte no mês seguinte.")
        if gasto_dia(c) + CUSTO_RESERVA > IA_TECTO_DIA:
            raise HTTPException(503, "Muitos redesenhos hoje. Tente amanhã.")
        agora = int(time.time())  # reserva já: pedidos simultâneos não passam todos o limite durante os ~30 s da geração
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "redesenho", i, agora)); c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (ip, "redesenho_ip", i, agora)); c.commit()
        feito = False
        if not _SEM_IA.acquire(blocking=False):
            raise HTTPException(503, "Muitos redesenhos em curso; tente daqui a pouco")
        try:
            enviada = _para_fornecedor((DADOS / "orig" / r["orig"]).read_bytes())
            prompt = prompts_ia.montar(lista, nivel, livre)
            pedido = ", ".join(prompts_ia.ID[x] for x in lista) + ((" " + livre) if livre else "")
            av = {"ok": None, "problemas": [], "evitar": ""}
            for tentativa in (1, 2):
                try:
                    png, forn, custo = ia.gerar(enviada, prompt + (f" Avoid these defects seen in a previous attempt: {av['evitar']}" if tentativa == 2 else ""), "nb2" if tentativa == 2 else "mai")
                except ia.IAIndisponivel:
                    if tentativa == 1:
                        raise
                    break  # a 2.ª tentativa falhou: fica a 1.ª (com os seus defeitos, vai para a fila)
                c.execute("INSERT INTO ia_gasto VALUES(?,?,?,?)", (int(time.time()), custo, forn, i))
                c.commit()
                feito = True  # já houve gasto: retirar a meio já não devolve o limite (era um contorno do tecto)
                im = Image.open(io.BytesIO(png)); im.load()
                det = privacidade.detectar(im)  # a imagem gerada parte do original: confirma que não tem caras nem matrículas
                limpa = not det["falhou"] and det["caras"] == 0 and det["matriculas"] == 0
                if not limpa:
                    break  # vai para a fila de revisão; não se envia a mais ninguém
                av = avaliar_redesenho(enviada, im, pedido)
                c.execute("INSERT INTO ia_gasto VALUES(?,?,?,?)", (int(time.time()), avaliacao.CUSTO, "aval", i))
                c.commit()
                if av["ok"] is not False or gasto_mes(c) + ia.CUSTO["nb2"] + avaliacao.CUSTO > IA_TECTO_USD:
                    break
        except ia.IAIndisponivel:
            raise HTTPException(502, "Não foi possível gerar a imagem agora. Tente mais tarde.")
        finally:
            _SEM_IA.release()
        # A imagem gerada parte do original (pode ter caras/matrículas): o autor vê-a por URL não adivinhável; vai ao mapa só se o detector não achar nada
        # e a avaliação não apontar defeitos; senão fica na fila de revisão (com o motivo).
        if (c.execute("SELECT estado FROM contributos WHERE id=?", (i,)).fetchone() or ["x"])[0] != "publicado":
            raise HTTPException(410, "O contributo foi retirado entretanto")  # não regravar ficheiros de um contributo retirado
        chave = secrets.token_hex(8)
        nome = f"{i}_{chave}.jpg"
        (DADOS / "ia" / f"{i}_{chave}_antes.jpg").write_bytes(enviada)  # «antes» com caras e matrículas cobertas, só para o cartão do autor
        rot = rotular_ia(im)
        rot.save(DADOS / "ia" / nome, "JPEG", quality=88)
        (DADOS / "iapub").mkdir(exist_ok=True)
        rot.save(DADOS / "iapub" / f"{i}.jpg", "JPEG", quality=88)
        aviso = "; ".join(av["problemas"]) if av["ok"] is False else None
        anteriores = c.execute("SELECT COUNT(*) FROM acoes WHERE tipo='redesenho' AND alvo=?", (i,)).fetchone()[0]
        # «outra visão» com outro foco: o tipo/texto do mapa já não bate certo, vai à revisão. Texto livre do público
        # também: vai sempre à revisão (revisão de segurança 2026-12-15: um insulto no campo livre ia ao mapa sem ninguém ver)
        # foto ainda por rever (revisto=0): o redesenho também espera, senão aprovar a foto publicava-o sem ninguém o ver
        publica = limpa and av["ok"] is not False and anteriores <= 1 and not livre and r["revisto"] == 1
        c.execute("UPDATE contributos SET ia=?, aviso=? WHERE id=?", (1 if publica else 0, aviso, i))  # limpa e sem defeitos → no mapa; dúvida → fila de revisão
        c.commit()
        feito = True
        return {"url": f"/ia/{nome}", "antes": f"/ia/{i}_{chave}_antes.jpg", "fornecedor": forn, "publicada": publica, "defeitos": av["problemas"] if av["ok"] is False else []}
    except BaseException:
        if not feito:
            c.execute("DELETE FROM acoes WHERE tipo IN('redesenho','redesenho_ip') AND alvo=? AND quando=? AND disp IN(?,?)", (i, agora, disp, ip)); c.commit()
        raise
    finally:
        c.close()


@app.get("/api/contributos/{i}/redesenho")
def ultimo_redesenho(i: int, req: Request):
    """Devolve o último redesenho ao autor (cabeçalho x-token): recupera o resultado se a ligação caiu a meio da geração."""
    tk = req.headers.get("x-token", "")
    c = ligar()
    try:
        r = c.execute("SELECT token_hash, ia, aviso FROM contributos WHERE id=? AND estado='publicado'", (i,)).fetchone()
        if not r or not tk or not hmac.compare_digest(r["token_hash"], hashlib.sha256(tk.encode()).hexdigest()):
            raise HTTPException(403, "Só quem enviou pode ver o redesenho")
    finally:
        c.close()
    fs = [f for f in (DADOS / "ia").glob(f"{i}_*.jpg") if not f.name.endswith("_antes.jpg")]
    if not fs:
        raise HTTPException(404, "Ainda não há redesenho")
    f = max(fs, key=lambda x: x.stat().st_mtime)
    return {"url": f"/ia/{f.name}", "antes": f"/ia/{f.stem}_antes.jpg", "publicada": r["ia"] == 1,
            "defeitos": [x for x in (r["aviso"] or "").split("; ") if x]}


@app.get("/ia/{nome}")
def imagem_ia(nome: str):
    f = (DADOS / "ia" / nome).resolve()
    if f.parent != (DADOS / "ia").resolve() or not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})


@app.get("/api/saude")
def saude():
    return {"ok": True}


# desenvolvimento: serve a PWA em /  (no VPS serve-a o Jekyll em /imagina/)
if (RAIZ.parent / "assets").exists():
    app.mount("/assets", StaticFiles(directory=RAIZ.parent / "assets"), name="assets")


@app.get("/favicon.png")
def favicon():
    return FileResponse(RAIZ.parent / "favicon.png")


if (RAIZ / "web").exists():
    app.mount("/", StaticFiles(directory=RAIZ / "web", html=True), name="web")
