"""Testes da API (venv_app): pytest App/tests -q"""
import io, os, sqlite3, sys, time
from pathlib import Path

import pytest

pytest.importorskip("fastapi", reason="correr no venv_app (ver App/CLAUDE.md)")
from fastapi.testclient import TestClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def cli(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_DADOS", str(tmp_path))
    for m in [m for m in sys.modules if m == "api.app" or m == "api"]:
        del sys.modules[m]
    from api import app as A
    with TestClient(A.app) as c:
        c.A = A
        yield c


def jpg(com_exif=True, tam=(1200, 800)):
    im = Image.new("RGB", tam, (120, 160, 120))
    for x in range(0, tam[0], 40):
        for y in range(0, tam[1], 40):
            im.putpixel((x, y), (0, 0, 0))
    b = io.BytesIO()
    ex = Image.Exif()
    ex[0x010F] = "FabricanteSecreto"
    im.save(b, "JPEG", exif=ex.tobytes() if com_exif else b"")
    return b.getvalue()


DADOS = dict(lat="41.1488", lng="-8.6064", pol="p", tipo="buraco", texto="Buraco fundo no passeio")


def enviar(c, **kw):
    d = {**DADOS, **kw}
    return c.post("/api/contributos", data=d, files={"foto": ("f.jpg", jpg(), "image/jpeg")})


def test_criar_e_listar(cli):
    r = enviar(cli)
    assert r.status_code == 201 and r.json()["token"]
    ls = cli.get("/api/contributos").json()
    assert len(ls) == 1 and ls[0]["tipo"] == "buraco" and ls[0]["foto"].endswith(".jpg")
    assert "token" not in ls[0] and "disp" not in ls[0]
    assert cli.get(ls[0]["foto"]).status_code == 200


def test_foto_publica_sem_exif_e_pequena(cli):
    i = enviar(cli).json()["id"]
    im = Image.open(io.BytesIO(cli.get(f"/fotos/{i}.jpg").content))
    assert max(im.size) <= 800 and not im.getexif()


def test_fora_do_porto(cli):
    assert enviar(cli, lat="41.1579", lng="-8.6291").status_code == 201  # Foz, dentro
    assert enviar(cli, lat="41.2000", lng="-8.5000").status_code == 422  # Maia/Gondomar
    assert enviar(cli, lat="38.7", lng="-9.1").status_code == 422        # Lisboa


def test_validacao(cli):
    assert enviar(cli, tipo="inexistente").status_code == 422
    assert enviar(cli, pol="i", tipo="buraco").status_code == 422
    assert enviar(cli, texto="ab").status_code == 422
    r = cli.post("/api/contributos", data=DADOS, files={"foto": ("f.jpg", b"nao sou imagem", "image/jpeg")})
    assert r.status_code == 415


def test_limite_por_dispositivo(cli):
    for _ in range(cli.A.LIM_HORA):
        assert enviar(cli).status_code == 201
    assert enviar(cli).status_code == 429


def test_apoio_uma_vez(cli):
    i = enviar(cli).json()["id"]
    assert cli.post(f"/api/contributos/{i}/apoio").json()["apoios"] == 1
    assert cli.post(f"/api/contributos/{i}/apoio").status_code == 409


def test_denuncia_oculta(cli):
    i = enviar(cli).json()["id"]
    assert cli.post(f"/api/contributos/{i}/denuncia", data={"motivo": "Aparece uma pessoa"}).status_code == 200
    assert cli.get("/api/contributos").json() == []
    assert cli.get(f"/fotos/{i}.jpg").status_code == 404


def test_retirar_com_token(cli):
    r = enviar(cli).json()
    assert cli.post(f"/api/contributos/{r['id']}/retirar", data={"token": "errado"}).status_code == 403
    assert cli.post(f"/api/contributos/{r['id']}/retirar", data={"token": r["token"]}).status_code == 200
    assert cli.get("/api/contributos").json() == []
    assert not (cli.A.DADOS / "orig" / f"{r['id']}.jpg").exists()


def test_retencao_apaga_originais_antigos(cli):
    i = enviar(cli).json()["id"]
    f = cli.A.DADOS / "orig" / f"{i}.jpg"
    assert f.exists()
    c = sqlite3.connect(cli.A.DADOS / "app.db")
    c.execute("UPDATE contributos SET criado=? WHERE id=?", (int(time.time()) - 5 * 86400, i)); c.commit(); c.close()
    assert cli.A.limpar_originais() == 1 and not f.exists()
    assert cli.get("/api/contributos").json()[0]["id"] == i  # publicação mantém-se
