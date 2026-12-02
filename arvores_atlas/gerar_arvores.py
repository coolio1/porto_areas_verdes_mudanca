"""Atlas das árvores do Porto · passo 2: gera `arvores/index.html` a partir de `saida/dados.json`.

Uso (venv ou Python do sistema; só biblioteca padrão):  python arvores_atlas/gerar_arvores.py
O HTML sai com CSS, JS e dados inline (abre em file://). Nunca editar `arvores/index.html` à mão.
Os números do texto saem dos dados (placeholders `{{chave}}` do template), nunca escritos à mão.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))

import carto  # noqa: E402
import nav  # noqa: E402

NBSP = " "
GENEROS_DESTAQUE = ["Quercus", "Acer", "Platanus", "Pinus", "Populus", "Camellia"]
PLATANO_BARCELONA = "27,7 %"   # prancha II de «A forest in the grid» (plátano em % das árvores de rua de Barcelona)


def inteiro(n):
    s = f"{int(n):,}".replace(",", NBSP)
    return s if int(n) >= 10000 else str(int(n))


def pct(x, casas=1):
    return f"{x * 100:.{casas}f}".replace(".", ",") + NBSP + "%"


def decimal(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


def quem(nome):
    """«a união de freguesias de X» ou «a freguesia de X», conforme o nome do CAOP."""
    return "a união de freguesias de " + nome.replace("União das freguesias de ", "") if nome.startswith("União") else "a freguesia de " + nome


def numeros(d):
    n = d["total"]
    esp = d["especies"]
    gen = Counter()
    for e in esp:
        gen[e["nome"].split()[0]] += e["n"]
    a = d["arvores"]
    nome_g = [e["nome"].split()[0] for e in esp]
    rua_g, freg_g = Counter(), {}
    tot_g = Counter()
    for i in range(n):
        g = nome_g[a["esp"][i]]
        tot_g[g] += 1
        rua_g[g] += a["rua"][i]
        freg_g.setdefault(g, Counter())[a["fr"][i]] += 1
    m = {"n_total": inteiro(n), "n_esp": str(len(esp)), "n_fora": str(d["fora"])}
    m["n_camelia"] = inteiro(next(e["n"] for e in esp if e["nome"] == "Camellia japonica"))
    ate40 = sum(1 for i in range(n) if a["idade"][i] != 255 and a["idade"][i] <= 3)
    m["pct_ate40"] = pct(ate40 / n, 0)
    m["n_sem_idade"] = inteiro(sum(1 for v in a["idade"] if v == 255))
    seis = sum(gen[g] for g in GENEROS_DESTAQUE)
    m["pct_seis"] = pct(seis / n, 0)
    for g in GENEROS_DESTAQUE:
        m[f"n_{g}"] = inteiro(gen[g])
        m[f"pct_{g}"] = pct(gen[g] / n)
        m[f"rua_{g}"] = pct(rua_g[g] / tot_g[g], 0)
    rua_total = sum(rua_g.values())
    m["rs_Acer"], m["rs_Pinus"] = pct(rua_g["Acer"] / rua_total), pct(rua_g["Pinus"] / rua_total)
    m["simpson_gen"] = decimal(1 - sum((v / n) ** 2 for v in tot_g.values()), 2)
    f_pop, c_pop = freg_g["Populus"].most_common(1)[0]
    q_pop = quem(d["freguesias"][f_pop])
    m["freg_Populus"] = q_pop[0].upper() + q_pop[1:]
    m["freg_pct_Populus"] = pct(c_pop / tot_g["Populus"], 0)
    m["simpson_min"] = decimal(min(f["simpson"] for f in d["por_freguesia"]) - 0.005, 2)
    m["pct_pl_bcn"] = PLATANO_BARCELONA
    nomes_inv = set(d["invasoras"])
    inv = sum(e["n"] for e in esp if e["nome"] in nomes_inv)
    m["n_inv"], m["pct_inv"], m["n_inv_esp"] = inteiro(inv), pct(inv / n), str(len(nomes_inv))
    m["n_acacia"] = inteiro(sum(e["n"] for e in esp if e["nome"].startswith("Acacia")))
    m["n_negundo"] = inteiro(sum(e["n"] for e in esp if e["nome"].startswith("Acer negundo")))
    km, com = d["rua_km_total"], d["rua_km_com_arvore"]
    m["km_ruas"], m["km_com"], m["km_sem"] = decimal(km), decimal(com), decimal(km - com)
    m["pct_ruas_com"] = pct(com / km, 0)
    pf = sorted(d["por_freguesia"], key=lambda f: f["por_100m"])
    pior, melhor = pf[0], pf[-1]
    curto = quem
    m["freg_melhor"], m["d_melhor"], m["m_melhor"] = curto(melhor["freguesia"]), decimal(melhor["por_100m"], 2), str(round(100 / melhor["por_100m"]))
    m["Freg_melhor"] = m["freg_melhor"][0].upper() + m["freg_melhor"][1:]
    m["freg_pior"], m["d_pior"], m["m_pior"] = curto(pior["freguesia"]), decimal(pior["por_100m"], 2), str(round(100 / pior["por_100m"]))
    cl = d["classificadas"]
    m["n_classif"] = str(len(cl))
    m["n_2005"] = str(sum(1 for c in cl if c["data"].startswith("2005")))
    n81 = sum(1 for c in cl if c["idade"] == "81-100")
    m["n_81_100"] = f"{n81} das {len(cl)}"
    m["pct_classif"] = pct(len(cl) / n)
    m["n_Metrosideros"] = str(sum(1 for c in cl if c["especie"] == "Metrosideros excelsa"))
    m["n_Phoenix"] = str(sum(1 for c in cl if c["especie"] == "Phoenix canariensis"))
    return m


def renderizar(d):
    t = (AQUI / "template.html").read_text(encoding="utf-8")
    m = numeros(d)
    t = re.sub(r"\{\{(\w+)\}\}", lambda x: m[x.group(1)], t)           # KeyError = placeholder sem dado: falha alto
    dados = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    t = (t.replace("__NAV__", nav.get_nav("arvores/", depth=1, menu="barra", rodape="leitura",
                                          fontes="Câmara Municipal do Porto (arvoredo, árvores classificadas, Plano de Arborização), OpenStreetMap, CAOP 2025"))
         .replace("__CSS__", (AQUI / "atlas.css").read_text(encoding="utf-8"))
         .replace("__JS__", (AQUI / "atlas.js").read_text(encoding="utf-8"))
         .replace("__DADOS__", dados))
    return carto.aplicar_chave(t)


def main():
    d = json.loads((AQUI / "saida" / "dados.json").read_text(encoding="utf-8"))
    html = renderizar(d)
    saida = RAIZ / "arvores" / "index.html"
    saida.parent.mkdir(exist_ok=True)
    saida.write_text(html, encoding="utf-8")
    print(f"gravado {saida} ({saida.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
