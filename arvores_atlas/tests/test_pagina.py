"""Testes da página gerada: placeholders resolvidos, dados inline, números do texto batem com os dados."""
import json
import re
import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))
SAIDA = AQUI / "saida" / "dados.json"
pytestmark = pytest.mark.skipif(not SAIDA.exists(), reason="correr gerar_dados.py primeiro")

import gerar_arvores as g  # noqa: E402


@pytest.fixture(scope="module")
def d():
    return json.loads(SAIDA.read_text(encoding="utf-8"))


def test_sem_placeholders_por_resolver(d):
    h = g.renderizar(d)
    assert "{{" not in h and not re.search(r"__(NAV|CSS|JS|DADOS)__", h)
    assert 'id="dados"' in h and "fetch(" not in h          # dados inline, nunca fetch()


def test_numeros_do_texto_batem_com_os_dados(d):
    m = g.numeros(d)
    assert m["n_total"].replace("\u00a0", "") == str(d["total"])
    assert m["n_classif"] == str(len(d["classificadas"])) == "238"
    assert int(m["n_inv"].replace("\u00a0", "")) <= d["total"]
    assert m["freg_melhor"].startswith(("a união", "a freguesia")) and m["freg_pior"].startswith(("a união", "a freguesia"))
    km, com = d["rua_km_total"], d["rua_km_com_arvore"]
    assert com < km
