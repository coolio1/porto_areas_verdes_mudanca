import json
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
    monkeypatch.setenv("PV_REVISAO", "0")
    monkeypatch.setenv("PV_FILTRO_CARAS", "0")
    monkeypatch.setenv("ADMIN_TOKEN", "segredo-teste")
    monkeypatch.setenv("PV_GEOCOD", "0")
    monkeypatch.setenv("PV_AVALIACAO", "0")  # sem rede nem custo nos testes; os testes da avaliação trocam avaliacao.avaliar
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


DADOS = dict(lat="41.1488", lng="-8.6064", pol="p", tipo="estreito", texto="Buraco fundo no passeio")


def enviar(c, **kw):
    d = {**DADOS, **kw}
    return c.post("/api/contributos", data=d, files={"foto": ("f.jpg", jpg(), "image/jpeg")})


def test_criar_e_listar(cli):
    r = enviar(cli)
    assert r.status_code == 201 and r.json()["token"]
    ls = cli.get("/api/contributos").json()
    assert len(ls) == 1 and ls[0]["tipo"] == "estreito" and ls[0]["foto"].endswith(".jpg")
    assert "token" not in ls[0] and "disp" not in ls[0]
    assert cli.get(ls[0]["foto"]).status_code == 200


def test_foto_publica_sem_exif_e_pequena(cli):
    i = enviar(cli).json()["id"]
    im = Image.open(io.BytesIO(cli.get(f"/fotos/{i}.jpg").content))
    assert max(im.size) <= 800 and not im.getexif()


def test_area_metropolitana(cli):
    assert enviar(cli, lat="41.1579", lng="-8.6291").status_code == 201  # Foz, dentro
    assert enviar(cli, lat="41.2000", lng="-8.5000").status_code == 201  # Maia/Gondomar: dentro da AMP
    assert enviar(cli, lat="41.5500", lng="-8.4200").status_code == 422  # Braga, fora da AMP
    assert enviar(cli, lat="38.7", lng="-9.1").status_code == 422        # Lisboa


def test_validacao(cli):
    assert enviar(cli, tipo="inexistente").status_code == 422
    assert enviar(cli, pol="i", tipo="estreito").status_code == 422
    assert enviar(cli, pol="p", tipo="buraco").status_code == 422  # a CMP trata buracos: ReportaPorto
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


# ---- redesenho com IA (fornecedores simulados) ----
def _ia_ok(monkeypatch, cli, custo=0.02):
    chamadas = []
    cli.primeiros = []

    def falso(foto, prompt, primeiro="mai"):
        chamadas.append(prompt)
        cli.primeiros.append(primeiro)
        b = io.BytesIO(); Image.new("RGB", (900, 600), (30, 140, 60)).save(b, "PNG")
        return b.getvalue(), "mai", custo
    monkeypatch.setattr(cli.A.ia, "gerar", falso)
    monkeypatch.setattr(cli.A.ia, "configurado", lambda: True)
    return chamadas


def test_redesenho_so_pelo_autor_e_com_rotulo(cli, monkeypatch):
    chamadas = _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    base = f"/api/contributos/{r['id']}/redesenho"
    assert cli.post(base, data={"token": "errado", "focos": "arvores"}).status_code == 403
    assert cli.post(base, data={"token": r["token"], "focos": "inexistente"}).status_code == 422
    assert cli.post(base, data={"token": r["token"], "focos": "arvores,ciclovia,bus,bancos,largo"}).status_code == 422
    ok = cli.post(base, data={"token": r["token"], "focos": "arvores,bancos", "nivel": "amb", "livre": 'mais sombra "{x}"'})
    assert ok.status_code == 200 and ok.json()["fornecedor"] == "mai"
    assert "mature street trees" in chamadas[0] and "pocket plaza" in chamadas[0] and "{" not in chamadas[0] and "ambitious" in chamadas[0]
    im = Image.open(io.BytesIO(cli.get(ok.json()["url"]).content))
    assert im.height <= 1024 and im.getpixel((im.width // 2, im.height - 3))[0] < 80  # barra escura do rótulo no fundo
    assert cli.post(base, data={"token": r["token"], "focos": "ciclovia"}).status_code == 200  # «outra visão»
    assert cli.post(base, data={"token": r["token"], "focos": "arvores"}).status_code == 429  # 2 por dia


def test_recuperar_ultimo_redesenho_so_o_autor(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    base = f"/api/contributos/{r['id']}/redesenho"
    assert cli.get(base, headers={"x-token": r["token"]}).status_code == 404  # ainda não há
    ok = cli.post(base, data={"token": r["token"], "focos": "arvores"}).json()
    assert cli.get(base, headers={"x-token": "errado"}).status_code == 403
    assert cli.get(base).status_code == 403
    rec = cli.get(base, headers={"x-token": r["token"]}).json()
    assert rec["url"] == ok["url"] and rec["antes"] == ok["antes"] and rec["publicada"] is True


def test_redesenho_limpo_vai_logo_para_o_mapa(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    ok = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).json()
    assert ok["publicada"] is True
    ls = cli.get("/api/contributos").json()
    assert ls[0]["ia"] == f"/ia-pub/{r['id']}.jpg"
    im = Image.open(io.BytesIO(cli.get(ls[0]["ia"]).content))
    assert im.getpixel((im.width // 2, im.height - 3))[0] < 80  # rótulo «GERADO POR IA» também na cópia pública


def test_redesenho_devolve_antes_saneado_e_texto_de_200(cli, monkeypatch):
    chamadas = _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    ok = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores", "livre": "a" * 300}).json()
    assert ("a" * 200) in chamadas[0] and ("a" * 201) not in chamadas[0]
    assert ok["antes"].startswith(f"/ia/{r['id']}_") and ok["antes"].endswith("_antes.jpg")
    assert cli.get(ok["antes"]).status_code == 200


def test_defeito_ia_metricas_e_exportacao(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"})
    assert cli.get("/api/contributos").json()[0]["ia"]
    assert cli.post(f"/api/contributos/{r['id']}/defeito-ia", data={"token": "errado"}).status_code == 403
    assert cli.post(f"/api/contributos/{r['id']}/defeito-ia", data={"token": r["token"], "motivo": "mão estranha"}).status_code == 200
    assert cli.get("/api/contributos").json()[0]["ia"] is None  # saiu do mapa
    adm = {"x-admin": cli.A.ADMIN_TOKEN}
    assert cli.get("/api/admin/metricas").status_code == 403
    m = cli.get("/api/admin/metricas", headers=adm).json()
    assert m["defeitos_ia_assinalados"] == 1 and m["redesenhos_30_dias"] == 1 and m["na_fila_revisao"] >= 1
    e = cli.get("/api/admin/exportacao", headers=adm).json()
    assert e["licenca"] == "CC BY 4.0" and "token" not in json.dumps(e) and len(e["contributos"]) == 1
    assert cli.get("/api/admin/exportacao?mes=2001-01", headers=adm).json()["contributos"] == []
    assert cli.get("/api/admin/exportacao?mes=xx", headers=adm).status_code == 422


def test_novas_intervencoes_no_prompt(cli, monkeypatch):
    chamadas = _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    ok = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "chuva,esplanada"})
    assert ok.status_code == 200 and "rain garden" in chamadas[0] and "cafe terrace" in chamadas[0]


def test_redesenho_so_com_texto_livre(cli, monkeypatch):
    chamadas = _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    base = f"/api/contributos/{r['id']}/redesenho"
    assert cli.post(base, data={"token": r["token"], "focos": "", "livre": "  "}).status_code == 422
    assert cli.post(base, data={"token": r["token"], "livre": "pôr mais verde"}).status_code == 200
    assert "pôr mais verde" in chamadas[0]


def test_redesenho_com_cara_ou_falha_do_detector_espera_na_fila(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    monkeypatch.setattr(cli.A.privacidade, "detectar", lambda im: {"caras": 1, "matriculas": 0, "falhou": False})
    ok = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).json()
    assert ok["publicada"] is False
    assert cli.get("/api/contributos").json()[0]["ia"] is None and cli.get(f"/ia-pub/{r['id']}.jpg").status_code == 404
    h = {"x-admin": "segredo-teste"}
    fila = cli.get("/api/admin/fila", headers=h).json()
    assert [(x["id"], x["alvo"]) for x in fila] == [(r["id"], "ia")] and cli.get(fila[0]["foto"], headers=h).status_code == 200
    assert cli.post(f"/api/admin/ia/{r['id']}/aprovar").status_code == 403  # sem código
    assert cli.post(f"/api/admin/ia/{r['id']}/aprovar", headers=h).status_code == 200
    assert cli.get(f"/ia-pub/{r['id']}.jpg").status_code == 200 and cli.get("/api/admin/fila", headers=h).json() == []
    # falha do detector = dúvida: fila; rejeitar apaga só o redesenho e o contributo continua
    monkeypatch.setattr(cli.A.privacidade, "detectar", lambda im: {"caras": 0, "matriculas": 0, "falhou": True})
    with cli.A.ligar() as c:
        c.execute("DELETE FROM acoes"); c.commit()
    assert cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).json()["publicada"] is False
    assert cli.post(f"/api/admin/ia/{r['id']}/rejeitar", headers=h).status_code == 200
    assert cli.get(f"/ia-pub/{r['id']}.jpg").status_code == 404 and len(cli.get("/api/contributos").json()) == 1


def test_fornecedor_nunca_recebe_o_original_nem_com_o_detector_avariado(cli, monkeypatch):
    recebido = []

    def falso(foto, prompt, primeiro="mai"):
        recebido.append(foto)
        b = io.BytesIO(); Image.new("RGB", (900, 600), (30, 140, 60)).save(b, "PNG")
        return b.getvalue(), "mai", 0.02
    monkeypatch.setattr(cli.A.ia, "gerar", falso)
    monkeypatch.setattr(cli.A.ia, "configurado", lambda: True)
    r = enviar(cli).json()
    base = f"/api/contributos/{r['id']}/redesenho"
    chamadas = []
    monkeypatch.setattr(cli.A.privacidade, "_caras", lambda im: chamadas.append("caras") or [(10, 10, 80, 80)])
    ok = cli.post(base, data={"token": r["token"], "focos": "arvores"})
    assert ok.status_code == 200 and chamadas and Image.open(io.BytesIO(recebido[0])).size[0] <= 1280
    assert recebido[0] != (cli.A.DADOS / "orig" / f"{r['id']}.jpg").read_bytes()  # não é o original
    def avaria(im): raise RuntimeError("detector avariado")
    monkeypatch.setattr(cli.A.privacidade, "_caras", avaria)
    with cli.A.ligar() as c:
        c.execute("DELETE FROM acoes"); c.commit()
    n = len(recebido)
    assert cli.post(base, data={"token": r["token"], "focos": "arvores"}).status_code == 503 and len(recebido) == n  # nada vai ao fornecedor


def test_outra_ideia_grava(cli):
    assert enviar(cli, pol="i", tipo="outroi").status_code == 201


def test_redesenho_tecto_mensal(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    monkeypatch.setattr(cli.A, "IA_TECTO_USD", 0.05)  # menos que o pior custo (0,068)
    r = enviar(cli).json()
    x = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"})
    assert x.status_code == 503 and "limite" in x.json()["detail"]


def test_redesenho_sem_original_410(cli, monkeypatch):
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    (cli.A.DADOS / "orig" / f"{r['id']}.jpg").unlink()
    assert cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).status_code == 410


def test_config_e_imagem_ia_inexistente(cli, monkeypatch):
    monkeypatch.setattr(cli.A.ia, "configurado", lambda: False)
    assert cli.get("/api/config").json() == {"redesenho": False}
    assert cli.get("/ia/..%2Fapp.db").status_code in (404, 422)
    assert cli.get("/ia/nao_existe.jpg").status_code == 404


def test_privacidade_falha_do_detector_da_desfoque_total(monkeypatch):
    pytest.importorskip("numpy")
    from api import privacidade
    monkeypatch.setattr(privacidade, "_caras", lambda im: (_ for _ in ()).throw(RuntimeError("x")))
    im = Image.new("RGB", (900, 600), (200, 50, 50))
    for x in range(0, 900, 30):
        for y in range(0, 600, 30):
            im.putpixel((x, y), (0, 0, 0))
    out, info = privacidade.esbater(im)
    assert info["falhou"] and max(out.size) == 640


def test_fila_de_revisao(cli):
    cli.A.REVISAO = True
    i = enviar(cli).json()["id"]
    assert cli.get("/api/contributos").json() == []
    assert cli.get(f"/fotos/{i}.jpg").status_code == 404
    assert cli.get("/api/admin/fila").status_code == 403
    h = {"x-admin": "segredo-teste"}
    assert [r["id"] for r in cli.get("/api/admin/fila", headers=h).json()] == [i]
    assert cli.get(f"/api/admin/foto/{i}.jpg", headers=h).status_code == 200
    assert cli.post(f"/api/admin/{i}/aprovar", headers=h).status_code == 200
    assert [r["id"] for r in cli.get("/api/contributos").json()] == [i]


def test_rua_geocodificada_e_copia_de_seguranca(cli, monkeypatch):
    monkeypatch.setattr(cli.A.geocod, "rua", lambda la, lo: "Rua de Teste")
    r = cli.post("/api/contributos", data=DADOS, files={"foto": ("f.jpg", jpg(), "image/jpeg")})
    assert r.status_code == 201
    assert cli.get("/api/contributos").json()[0]["rua"] == "Rua de Teste"
    f = cli.A.DADOS / "copias"
    assert len(list(f.glob("app-*.db"))) == 1  # feita ao arrancar
    assert cli.A.copiar_seguranca() is None  # só uma por dia
    for n in range(10):
        (f / f"app-2020010{n}.db").write_bytes(b"x")
    (f / "app-20991231.db").unlink(missing_ok=True)
    (f / "app-20200101.db").unlink()
    from datetime import datetime, timezone
    (f / f"app-{datetime.now(timezone.utc):%Y%m%d}.db").unlink()
    cli.A.copiar_seguranca()
    assert len(list(f.glob("app-*.db"))) == 7


def test_cors_so_para_o_site(cli):
    ok = cli.options("/api/contributos", headers={"Origin": "https://portoverde.pt", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "https://portoverde.pt"
    mau = cli.options("/api/contributos", headers={"Origin": "https://outro.exemplo", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in mau.headers


def test_freguesia_do_ponto():
    from api.app import freguesia_de
    assert freguesia_de(41.1520, -8.6760).startswith("União das freguesias de Aldoar")  # Foz
    assert freguesia_de(41.1488, -8.6064) == "União das freguesias de Cedofeita, Santo Ildefonso, Sé, Miragaia, São Nicolau e Vitória"
    assert freguesia_de(38.7, -9.1) is None


def test_redesenho_com_defeitos_repete_uma_vez_e_vai_para_a_fila(cli, monkeypatch):
    from api import avaliacao
    _ia_ok(monkeypatch, cli)
    chamadas = []
    monkeypatch.setattr(avaliacao, "avaliar", lambda a, d, p: chamadas.append(p) or {"ok": False, "problemas": ["Carros em cima do passeio"], "evitar": "no cars on pavements"})
    r = enviar(cli).json()
    out = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).json()
    assert cli.primeiros == ["mai", "nb2"]  # a repetição usa o outro modelo
    assert len(chamadas) == 2 and out["publicada"] is False and out["defeitos"] == ["Carros em cima do passeio"]
    assert not cli.get("/api/contributos").json() or cli.get("/api/contributos").json()[0]["ia"] is None


def test_redesenho_passa_na_segunda_tentativa_e_vai_ao_mapa(cli, monkeypatch):
    from api import avaliacao
    _ia_ok(monkeypatch, cli)
    res = iter([{"ok": False, "problemas": ["Texto inventado"], "evitar": "no text"}, {"ok": True, "problemas": [], "evitar": ""}])
    monkeypatch.setattr(avaliacao, "avaliar", lambda a, d, p: next(res))
    r = enviar(cli).json()
    out = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).json()
    assert out["publicada"] is True and out["defeitos"] == []


def test_concelho_do_ponto():
    from api.app import concelho_de
    assert concelho_de(41.1579, -8.6291) == "Porto"
    assert concelho_de(41.1333, -8.6100) == "Vila Nova de Gaia"
    assert concelho_de(41.1850, -8.7000) == "Matosinhos"
    assert concelho_de(38.7, -9.1) is None


def test_denuncia_vai_para_a_fila_e_pode_ser_reposta(cli, monkeypatch):
    monkeypatch.setattr(cli.A, "ADMIN_TOKEN", "segredo-teste")
    i = enviar(cli).json()["id"]
    assert cli.post(f"/api/contributos/{i}/denuncia", data={"motivo": "Aparece uma pessoa"}).status_code == 200
    h = {"x-admin": "segredo-teste"}
    fila = cli.get("/api/admin/fila", headers=h).json()
    assert [(x["id"], x["alvo"]) for x in fila if x["texto"].startswith("DENUNCIADO")] == [(i, "foto")]
    assert cli.post(f"/api/admin/{i}/aprovar", headers=h).status_code == 200
    assert [x["id"] for x in cli.get("/api/contributos").json()] == [i]  # reposto no mapa


def test_imagem_com_demasiados_megapixeis_recusada(cli):
    import io
    from PIL import Image
    b = io.BytesIO(); Image.new("L", (6000, 5000)).save(b, "JPEG")  # ~30 MP, ficheiro minúsculo
    r = cli.post("/api/contributos", data=DADOS, files={"foto": ("f.jpg", b.getvalue(), "image/jpeg")})
    assert r.status_code == 413


def test_redesenho_com_texto_livre_vai_sempre_a_revisao(cli, monkeypatch):
    # revisão de segurança 2026-12-15: o campo livre do público não chega ao mapa sem ninguém ver
    _ia_ok(monkeypatch, cli)
    r = enviar(cli).json()
    ok = cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores", "livre": "mais verde"}).json()
    assert ok["publicada"] is False
    assert cli.get("/api/contributos").json()[0]["ia"] in (None, "")


def test_denuncia_nao_privada_so_oculta_com_3_ip_diferentes(cli, monkeypatch):
    i = enviar(cli).json()["id"]
    ips = iter(["a" * 24, "b" * 24, "c" * 24])
    monkeypatch.setattr(cli.A, "dispositivo_ip", lambda req: next(ips))
    monkeypatch.setattr(cli.A, "dispositivo", lambda req: "d" + str(id(req)))
    for n in (1, 2):
        assert cli.post(f"/api/contributos/{i}/denuncia", data={"motivo": "Conteúdo ofensivo"}).status_code == 200
        assert len(cli.get("/api/contributos").json()) == 1, f"escondido com {n} denúncia(s)"
    assert cli.post(f"/api/contributos/{i}/denuncia", data={"motivo": "Conteúdo ofensivo"}).status_code == 200
    assert cli.get("/api/contributos").json() == []


def test_comentario_jpeg_nao_chega_ao_mapa(cli):
    im = Image.new("RGB", (400, 300), (120, 160, 120)); b = io.BytesIO()
    im.save(b, "JPEG", comment=b"GPS 41.15,-8.61 Joao")
    r = cli.post("/api/contributos", data=DADOS, files={"foto": ("f.jpg", b.getvalue(), "image/jpeg")})
    assert r.status_code == 201
    i = r.json()["id"]
    assert b"Joao" not in cli.get(f"/fotos/{i}.jpg").content
    assert b"Joao" not in (cli.A.DADOS / "orig" / f"{i}.jpg").read_bytes()


def test_png_grande_e_formato_raro_recusados(cli):
    b = io.BytesIO(); Image.new("RGB", (4000, 3500), (1, 2, 3)).save(b, "PNG")  # 14 MP: acima do tecto de 12 MP para não-JPEG
    r = cli.post("/api/contributos", data=DADOS, files={"foto": ("f.png", b.getvalue(), "image/png")})
    assert r.status_code == 413
    t = io.BytesIO(); Image.new("RGB", (50, 50)).save(t, "TIFF")
    assert cli.post("/api/contributos", data=DADOS, files={"foto": ("f.tif", t.getvalue(), "image/tiff")}).status_code == 415


def test_retirar_apaga_texto_e_posicao(cli):
    r = enviar(cli, texto="Escreva-me para o numero 912345678").json()
    assert cli.post(f"/api/contributos/{r['id']}/retirar", data={"token": r["token"]}).status_code == 200
    l = sqlite3.connect(cli.A.DADOS / "app.db").execute("SELECT texto, rua, lat, lng, estado FROM contributos WHERE id=?", (r["id"],)).fetchone()
    assert l == ("", None, 0.0, 0.0, "retirado")


def test_padrao_de_matricula_apanha_formas_com_ruido():
    from api import privacidade as P
    for t in ["AB-12-CD", "PAB-12-CD", "ruido AB-12-CD", "1234 ABC", "12-AB-34"]:
        assert P._parece_matricula(t), t
    for t in ["PORTO", "Rua de Cedofeita", "2025", "AB"]:
        assert not P._parece_matricula(t), t


def test_openapi_e_apoio_por_ip(cli):
    assert cli.get("/openapi.json").status_code == 404
    r = enviar(cli).json()
    assert cli.post(f"/api/contributos/{r['id']}/apoio", headers={"user-agent": "A"}).status_code == 200
    assert cli.post(f"/api/contributos/{r['id']}/apoio", headers={"user-agent": "B"}).status_code == 409  # outro User-Agent, mesmo IP


def test_redesenho_retirado_a_meio_nao_devolve_o_limite(cli, monkeypatch):
    monkeypatch.setattr(cli.A.ia, "configurado", lambda: True)
    monkeypatch.setattr(cli.A.privacidade, "sanear_para_ia", lambda im, lado=1280: im.convert("RGB"))
    r = enviar(cli).json()

    def gerar(img, prompt, forn="mai"):
        cli.post(f"/api/contributos/{r['id']}/retirar", data={"token": r["token"]})  # retirado durante a geração
        b = io.BytesIO(); Image.new("RGB", (64, 64)).save(b, "PNG")
        return b.getvalue(), "mai", 0.02
    monkeypatch.setattr(cli.A.ia, "gerar", gerar)
    assert cli.post(f"/api/contributos/{r['id']}/redesenho", data={"token": r["token"], "focos": "arvores"}).status_code == 410
    n = sqlite3.connect(cli.A.DADOS / "app.db").execute("SELECT COUNT(*) FROM acoes WHERE tipo='redesenho'").fetchone()[0]
    assert n == 1  # a reserva fica: o gasto já foi feito
