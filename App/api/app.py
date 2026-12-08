"""API da App «Porto Verde» (contributos de melhoria da via pública).

Uso (a partir de App/): <venv_app>\\Scripts\\python.exe -m uvicorn api.app:app --port 8800
Dados em App/dados/ (gitignored): app.db, orig/ (originais, apagados ao fim de ORIG_DIAS), pub/ (imagem pública), segredo.txt.
Imagem pública = redimensionada a 800 px, sem EXIF e com DESFOQUE TOTAL provisório; o desfoque só de caras e matrículas
fica por fazer (spike no VPS). Sem esse filtro, nunca mostrar a foto desfocada à parte.
"""
from contextlib import asynccontextmanager
import hashlib, hmac, io, json, secrets, sqlite3, time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageFilter, ImageOps

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = Path(__import__("os").environ.get("APP_DADOS", RAIZ / "dados"))
(DADOS / "orig").mkdir(parents=True, exist_ok=True)
(DADOS / "pub").mkdir(parents=True, exist_ok=True)

ORIG_DIAS = 3
MAX_BYTES = 8 * 1024 * 1024
LIM_HORA, LIM_DIA = 5, 12
# Vocabulário de tipos (ids = protótipo; fonte única futura: casos_pipeline/modelo.py GRUPOS)
TIPOS = {"p": {"estreito", "obstaculo", "buraco", "semaforo", "faltapass", "outrop"},
         "i": {"arvores", "ciclovia", "bus", "largo", "bancos", "passadeira"}}
PORTO = json.loads((AQUI / "porto.geojson").read_text(encoding="utf-8"))["coordinates"][0]


def dentro_do_porto(lat: float, lng: float) -> bool:
    """Ponto no polígono do concelho (CAOP 2025, dtmn 1312, simplificado a ~20 m)."""
    dentro = False
    j = len(PORTO) - 1
    for i in range(len(PORTO)):
        xi, yi = PORTO[i]; xj, yj = PORTO[j]
        if (yi > lat) != (yj > lat) and lng < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def segredo() -> bytes:
    f = DADOS / "segredo.txt"
    if not f.exists():
        f.write_text(secrets.token_hex(32))
    return f.read_text().strip().encode()


def dispositivo(req: Request) -> str:
    """Identificador de limites: HMAC com segredo diário de IP+UA; não é guardado em claro nem entre dias."""
    ip = req.client.host if req.client else "?"
    dia = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    msg = f"{dia}|{ip}|{req.headers.get('user-agent', '')}".encode()
    return hmac.new(segredo(), msg, hashlib.sha256).hexdigest()[:24]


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
    CREATE TABLE IF NOT EXISTS denuncias(id INTEGER PRIMARY KEY, contributo INTEGER NOT NULL, motivo TEXT NOT NULL, quando INTEGER NOT NULL);
    """)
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
    return n


def tratar_imagem(dados: bytes) -> tuple[Image.Image, bytes]:
    """Devolve (imagem pública sem EXIF, original reencodado sem EXIF). Falha se não for uma imagem válida."""
    try:
        im = Image.open(io.BytesIO(dados)); im.load()
    except Exception:
        raise HTTPException(415, "Ficheiro não é uma imagem válida")
    if im.width * im.height > 60_000_000:
        raise HTTPException(413, "Imagem demasiado grande")
    im = ImageOps.exif_transpose(im).convert("RGB")
    orig = io.BytesIO(); im.save(orig, "JPEG", quality=90)  # reencode: sem EXIF
    im.thumbnail((800, 800))
    pub = im.filter(ImageFilter.GaussianBlur(max(6, im.width // 60)))  # provisório: desfoque total
    return pub, orig.getvalue()


def limite(c, disp: str, tipo: str, hora: int, dia: int):
    agora = int(time.time())
    h = c.execute("SELECT COUNT(*) FROM acoes WHERE disp=? AND tipo=? AND quando>?", (disp, tipo, agora - 3600)).fetchone()[0]
    d = c.execute("SELECT COUNT(*) FROM acoes WHERE disp=? AND tipo=? AND quando>?", (disp, tipo, agora - 86400)).fetchone()[0]
    if h >= hora or d >= dia:
        raise HTTPException(429, "Demasiados pedidos deste dispositivo; tente mais tarde")


def publico(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "criado": r["criado"], "lat": r["lat"], "lng": r["lng"], "pol": r["pol"], "tipo": r["tipo"],
            "texto": r["texto"], "apoios": r["apoios"], "foto": f"/fotos/{r['id']}.jpg"}


@asynccontextmanager
async def vida(_):
    limpar_originais()
    yield


app = FastAPI(title="Porto Verde · contributos", docs_url=None, redoc_url=None, lifespan=vida)


@app.get("/api/contributos")
def listar():
    c = ligar()
    try:
        return [publico(r) for r in c.execute("SELECT * FROM contributos WHERE estado='publicado' ORDER BY criado DESC LIMIT 2000")]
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
    if not dentro_do_porto(lat, lng):
        raise HTTPException(422, "Só aceitamos contributos dentro do concelho do Porto")
    dados = await foto.read(MAX_BYTES + 1)
    if len(dados) > MAX_BYTES:
        raise HTTPException(413, "Foto demasiado grande (máximo 8 MB)")
    c = ligar()
    try:
        disp = dispositivo(req)
        limite(c, disp, "criar", LIM_HORA, LIM_DIA)
        pub, orig = tratar_imagem(dados)
        token = secrets.token_urlsafe(16)
        cur = c.execute("INSERT INTO contributos(criado,lat,lng,pol,tipo,texto,token_hash,disp) VALUES(?,?,?,?,?,?,?,?)",
                        (int(time.time()), round(lat, 5), round(lng, 5), pol, tipo, texto, hashlib.sha256(token.encode()).hexdigest(), disp))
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
        disp = dispositivo(req)
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado'", (i,)).fetchone():
            raise HTTPException(404, "Não encontrado")
        if c.execute("SELECT 1 FROM acoes WHERE disp=? AND tipo='apoio' AND alvo=?", (disp, i)).fetchone():
            raise HTTPException(409, "Já apoiou")
        limite(c, disp, "apoio", 60, 200)
        c.execute("UPDATE contributos SET apoios=apoios+1 WHERE id=?", (i,))
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "apoio", i, int(time.time())))
        c.commit()
        return {"apoios": c.execute("SELECT apoios FROM contributos WHERE id=?", (i,)).fetchone()[0]}
    finally:
        c.close()


@app.post("/api/contributos/{i}/denuncia")
def denunciar(i: int, req: Request, motivo: str = Form(...)):
    c = ligar()
    try:
        disp = dispositivo(req)
        limite(c, disp, "denuncia", 10, 30)
        if not c.execute("SELECT 1 FROM contributos WHERE id=?", (i,)).fetchone():
            raise HTTPException(404, "Não encontrado")
        c.execute("INSERT INTO denuncias(contributo,motivo,quando) VALUES(?,?,?)", (i, motivo[:120], int(time.time())))
        c.execute("UPDATE contributos SET estado='oculto' WHERE id=? AND estado='publicado'", (i,))  # oculta já; a revisão decide
        c.execute("INSERT INTO acoes VALUES(?,?,?,?)", (disp, "denuncia", i, int(time.time())))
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
        c.execute("UPDATE contributos SET estado='retirado', orig=NULL WHERE id=?", (i,))
        (DADOS / "orig" / f"{i}.jpg").unlink(missing_ok=True)
        (DADOS / "pub" / f"{i}.jpg").unlink(missing_ok=True)
        c.commit()
        return {"ok": True}
    finally:
        c.close()


@app.get("/fotos/{i}.jpg")
def foto_publica(i: int):
    c = ligar()
    try:
        if not c.execute("SELECT 1 FROM contributos WHERE id=? AND estado='publicado'", (i,)).fetchone():
            raise HTTPException(404, "Não encontrada")
    finally:
        c.close()
    f = DADOS / "pub" / f"{i}.jpg"
    if not f.exists():
        raise HTTPException(404, "Não encontrada")
    return FileResponse(f, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/api/saude")
def saude():
    return {"ok": True}


# desenvolvimento: serve a PWA em /  (no VPS serve-a o Jekyll em /sugerir/)
if (RAIZ.parent / "assets").exists():
    app.mount("/assets", StaticFiles(directory=RAIZ.parent / "assets"), name="assets")


@app.get("/favicon.png")
def favicon():
    return FileResponse(RAIZ.parent / "favicon.png")


if (RAIZ / "web").exists():
    app.mount("/", StaticFiles(directory=RAIZ / "web", html=True), name="web")
