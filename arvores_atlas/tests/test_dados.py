"""Testes dos dados do atlas das árvores (correr com o venv: pytest arvores_atlas/tests)."""
import csv
import json
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parents[1]
SAIDA = AQUI / "saida" / "dados.json"
pytestmark = pytest.mark.skipif(not SAIDA.exists(), reason="correr gerar_dados.py primeiro")


@pytest.fixture(scope="module")
def d():
    return json.loads(SAIDA.read_text(encoding="utf-8"))


def test_total_bate_com_csv_menos_fora_do_concelho(d):
    with open(AQUI / "dados" / "arvoredo.csv", encoding="utf-8", newline="") as fh:
        n_csv = sum(1 for r in list(csv.reader(fh, quotechar="'"))[1:] if r and r[-1])
    assert 0 <= n_csv - d["total"] <= 50          # só se excluem as árvores fora do CAOP
    assert d["total"] == len(d["arvores"]["x"]) == sum(e["n"] for e in d["especies"])


def test_soma_por_freguesia_igual_ao_total(d):
    assert sum(f["arvores"] for f in d["por_freguesia"]) == d["total"]


def test_arrays_alinhados_e_dentro_da_caixa(d):
    a, o = d["arvores"], d["origem"]
    assert len(a["x"]) == len(a["y"]) == len(a["esp"]) == len(a["idade"]) == len(a["fr"])
    assert max(a["x"]) <= o["largura"] + 1 and max(a["y"]) <= o["altura"] + 1
    assert max(a["esp"]) < len(d["especies"]) and max(a["fr"]) < len(d["freguesias"])
    assert set(a["idade"]) <= set(range(len(d["idades"]))) | {255}


def test_classificadas_238_com_diploma(d):
    assert len(d["classificadas"]) == 238
    assert all(c["diploma"] for c in d["classificadas"])


def test_indices_em_intervalo(d):
    for f in d["por_freguesia"]:
        assert 0 <= f["simpson"] <= 1 and 0 < f["quota_dominante"] <= 1
        assert f["junto_rua"] <= f["arvores"]
