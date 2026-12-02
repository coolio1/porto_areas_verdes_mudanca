"""Arquivo datado do inventário das árvores e comparação entre versões (plantações e abates).

O inventário da Câmara não tem datas de plantação nem de abate; a única forma de as ter é comparar versões.
Cada versão fica em `arvores_atlas/arquivo/<AAAA-MM-DD>/` (data de actualização do conjunto no portal, não a do
descarregamento), com `arvoredo.csv`, `classificadas.csv` e `fonte.json` (SHA-256, data do descarregamento).
A pasta `arquivo/` está no .gitignore (CSV de ~6 MB por versão); vive no OneDrive.

Uso (só biblioteca padrão):
  python arvores_atlas/arquivo.py arquivar 2026-10-01     copia dados/*.csv para arquivo/2026-10-01/ (recusa sobrepor)
  python arvores_atlas/arquivo.py novo                     descarrega a versão actual do portal para uma pasta temporária e compara com a última arquivada
  python arvores_atlas/arquivo.py comparar 2026-10-01 2027-04-01   compara duas versões já arquivadas
Comparação: por `objectid`; relata acrescentadas, desaparecidas (abatidas ou retiradas do inventário), com espécie ou idade
alterada, e movidas > 2 m. Sem data de abate: «desaparecida» pode ser abate, correcção do inventário ou reclassificação.
"""
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

AQUI = Path(__file__).resolve().parent
DADOS, ARQUIVO = AQUI / "dados", AQUI / "arquivo"
FICHEIROS = ("arvoredo.csv", "classificadas.csv")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ler(p):
    """objectid → (espécie, nome comum, idade, x, y); CSV da CMP: aspas simples, última coluna 'x,y'."""
    with open(p, encoding="utf-8", newline="") as fh:
        rd = csv.reader(fh, quotechar="'")
        next(rd)
        d = {}
        for r in rd:
            if not r or not r[-1]:
                continue
            x, y = (float(v) for v in r[-1].split(","))
            d[r[0]] = (r[1], r[2], r[3], x, y)
    return d


def arquivar(data, origem=DADOS):
    destino = ARQUIVO / data
    if destino.exists():
        sys.exit(f"{destino} já existe: não se sobrepõe uma versão arquivada")
    for f in FICHEIROS:
        if not (origem / f).exists():
            sys.exit(f"falta {origem / f}")
    destino.mkdir(parents=True)
    info = {"versao": data, "descarregado": date.today().isoformat(), "ficheiros": {}}
    for f in FICHEIROS:
        (destino / f).write_bytes((origem / f).read_bytes())
        info["ficheiros"][f] = {"sha256": sha(destino / f), "bytes": (destino / f).stat().st_size}
    (destino / "fonte.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"arquivado em {destino}: {info['ficheiros']}")


def comparar(a, b):
    A, B = ler(a / "arvoredo.csv"), ler(b / "arvoredo.csv")
    novas, sumiram = B.keys() - A.keys(), A.keys() - B.keys()
    comuns = A.keys() & B.keys()
    esp = [k for k in comuns if A[k][0] != B[k][0]]
    idade = [k for k in comuns if A[k][2] != B[k][2]]
    moveu = [k for k in comuns if (A[k][3] - B[k][3]) ** 2 + (A[k][4] - B[k][4]) ** 2 > 4]
    print(f"{a.name}: {len(A)} árvores · {b.name}: {len(B)} árvores")
    print(f"acrescentadas {len(novas)} · desaparecidas {len(sumiram)} · espécie alterada {len(esp)} · idade alterada {len(idade)} · movidas >2 m {len(moveu)}")
    for titulo, ks, base in (("acrescentadas por espécie", novas, B), ("desaparecidas por espécie", sumiram, A)):
        c = Counter(base[k][0] for k in ks).most_common(8)
        if c:
            print(f"  {titulo}:", "; ".join(f"{e} {n}" for e, n in c))
    return {"novas": sorted(novas), "sumiram": sorted(sumiram), "especie": esp, "idade": idade, "movidas": moveu}


def main(argv):
    if len(argv) >= 3 and argv[1] == "arquivar":
        arquivar(argv[2])
    elif len(argv) == 4 and argv[1] == "comparar":
        comparar(ARQUIVO / argv[2], ARQUIVO / argv[3])
    elif len(argv) == 2 and argv[1] == "novo":
        sys.path.insert(0, str(AQUI))
        import tempfile
        import gerar_dados as g
        ultima = sorted(p for p in ARQUIVO.iterdir() if p.is_dir())[-1]
        tmp = Path(tempfile.mkdtemp(prefix="arvores_novo_"))
        g.descarregar(g.URL_ARVOREDO, tmp / "arvoredo.csv")
        g.descarregar(g.URL_CLASSIF, tmp / "classificadas.csv")
        if sha(tmp / "arvoredo.csv") == sha(ultima / "arvoredo.csv"):
            print(f"o portal ainda serve a versão arquivada ({ultima.name}): nada a comparar")
        else:
            print(f"versão nova em {tmp}; para a guardar: python arvores_atlas/arquivo.py arquivar <AAAA-MM-DD da actualização no portal> (depois de a copiar para dados/)")
            comparar_tmp = comparar(ultima, tmp)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
