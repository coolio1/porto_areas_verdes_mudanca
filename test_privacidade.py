"""Nada privado no que o site publica: originais, NIF, telefones e endereços pessoais."""

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).parent
# Contactos públicos de entidades já citados em artigos.
PUBLICOS = {"garra.ramal.alfandega@gmail.com"}
PADROES = {
    "NIF": r"\bNIF\b\W{0,5}\d{9}\b",
    "telemóvel": r"(?<![\w.\-/])(?:\+351 ?)?9[1236]\d(?: ?\d{3}){2}(?![\w.\-/])",
    "endereço pessoal": r"[\w.+-]+@(?:gmail|hotmail|outlook|sapo|live|yahoo)\.\w+",
}


def achados(nome: str, texto: str) -> list[str]:
    return [
        f"{nome}: {tipo}"
        for tipo, padrao in PADROES.items()
        if any(m.group(0) not in PUBLICOS for m in re.finditer(padrao, texto))
    ]


def _versionados() -> list[str]:
    r = subprocess.run(
        ["git", "ls-files", "-z"], cwd=RAIZ, capture_output=True, check=True
    )
    return [f for f in r.stdout.decode("utf-8").split("\0") if f]


def test_padroes_apanham_e_ignoram():
    assert achados("a", "NIF: 123456789, tel. 912 345 678, x@gmail.com")
    assert len(achados("a", "NIF: 123456789, tel. 912 345 678, x@gmail.com")) == 3
    assert not achados("b", "garra.ramal.alfandega@gmail.com /lei/53-a-2025-914316314")


def test_sem_originais_enviados():
    assert not [
        f for f in _versionados() if f.lower().endswith((".docx", ".eml", ".msg"))
    ]


def test_sem_dados_pessoais():
    maus = []
    for f in _versionados():
        if f.lower().endswith((".md", ".html", ".txt", ".yml")):
            texto = (RAIZ / f).read_text(encoding="utf-8", errors="ignore")
            maus += achados(f, texto)
    assert not maus, maus
