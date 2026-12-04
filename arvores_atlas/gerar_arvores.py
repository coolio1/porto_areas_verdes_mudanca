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
    m["freg_melhor"], m["d_melhor"], m["m_melhor"] = quem(melhor["freguesia"]), decimal(melhor["por_100m"], 2), str(round(100 / melhor["por_100m"]))
    m["Freg_melhor"] = m["freg_melhor"][0].upper() + m["freg_melhor"][1:]
    m["freg_pior"], m["d_pior"], m["m_pior"] = quem(pior["freguesia"]), decimal(pior["por_100m"], 2), str(round(100 / pior["por_100m"]))
    m["ach_f_melhor"], m["ach_f_pior"] = curto(melhor["freguesia"]), curto(pior["freguesia"])
    m["ach_razao"] = str(round(melhor["por_100m"] / pior["por_100m"]))
    novas_esp = Counter(a["esp"][i] for i in range(n) if a["idade"][i] == 0)
    j, c_novas = novas_esp.most_common(1)[0]
    m["ach_n"] = inteiro(c_novas)
    m["ach_esp"] = (esp[j]["comum"].split(";")[0] or esp[j]["nome"]).strip().lower()
    cl = d["classificadas"]
    m["n_classif"] = str(len(cl))
    m["n_2005"] = str(sum(1 for c in cl if c["data"].startswith("2005")))
    n81 = sum(1 for c in cl if c["idade"] == "81-100")
    m["n_81_100"] = f"{n81} das {len(cl)}"
    m["pct_classif"] = pct(len(cl) / n)
    m["n_Metrosideros"] = str(sum(1 for c in cl if c["especie"] == "Metrosideros excelsa"))
    m["n_Phoenix"] = str(sum(1 for c in cl if c["especie"] == "Phoenix canariensis"))
    m["n_fotos_certas"] = str(sum(1 for c in cl if c.get("foto") and not c["foto"].get("aprox")))
    m["n_fotos_aprox"] = str(sum(1 for c in cl if c.get("foto") and c["foto"].get("aprox")))
    m["n_sem_foto"] = str(sum(1 for c in cl if not c.get("foto")))
    m.update(numeros_extras(d.get("extras") or {}))
    m.update(numeros_calor(d.get("calor")))
    m.update(numeros_plano(d.get("plano")))
    return m


def curto(nome):
    t = nome.replace("União das freguesias de ", "")
    ps = re.split(r", | e ", t)
    return ps[0] + " e outras" if len(ps) > 2 else t


def lista_pt(itens):
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def numeros_extras(x):
    """Números das análises de `extras.json` (30-20-10, árvores novas, copa, equipamentos, casos)."""
    if not x:
        return {}
    m = {}
    dv, cid = x["diversidade"]["por_freguesia"], x["diversidade"]["cidade"]
    m["div_esp_cid"], m["div_gen_cid"] = pct(cid["esp_top_pct"] / 100), pct(cid["gen_top_pct"] / 100)
    m["div_esp_nome"] = cid["esp_top"]
    m["div_gen_nome"] = cid["gen_top"]
    esp_a = [curto(r["freguesia"]) for r in dv if r["esp_acima_10"]]
    gen_a = [curto(r["freguesia"]) for r in dv if r["gen_acima_20"]]
    m["div_freg_esp"] = lista_pt(esp_a) if esp_a else "nenhuma"
    m["div_freg_gen"] = lista_pt(gen_a) if gen_a else "nenhuma"
    m["div_n_esp"], m["div_n_gen"] = str(len(esp_a)), str(len(gen_a))
    nv = x["novas"]
    m["nov_n"], m["nov_pct"] = inteiro(nv["cidade"]["novas"]), pct(nv["cidade"]["pct"] / 100)
    mx, mn = max(nv["por_freguesia"], key=lambda r: r["pct"]), min(nv["por_freguesia"], key=lambda r: r["pct"])
    m["nov_max_f"], m["nov_max_p"] = curto(mx["freguesia"]), pct(mx["pct"] / 100)
    m["nov_min_f"], m["nov_min_p"] = curto(mn["freguesia"]), pct(mn["pct"] / 100)
    cp = x["copa"]
    m["copa_cid"], m["copa_cob"] = pct(cp["cidade_pct"] / 100), pct(cp["cobertura_dados_pct"] / 100, 0)
    m["copa_r_baixa"], m["copa_r_media"], m["copa_r_alta"] = (pct(v / 100, 0) for v in cp["ruas_pct"])
    m["copa_km_baixa"] = decimal(cp["ruas_km"][0], 0)
    pob = min(cp["por_freguesia"], key=lambda r: r["copa_pct"])
    m["copa_pior_f"], m["copa_pior_p"] = curto(pob["freguesia"]), pct(pob["copa_pct"] / 100)
    m["Copa_pior_f"] = m["copa_pior_f"]
    m["copa_cob_baixa"] = ", ".join(curto(r["freguesia"]) + " " + pct(r["cobertura_dados_pct"] / 100, 0) for r in cp["por_freguesia"] if r["cobertura_dados_pct"] < 95)
    eq = x["equipamentos"]["por_tipo"]
    tot = sum(v["n"] for v in eq.values())
    sem = sum(v["sem_arvore"] for v in eq.values())
    m["eq_n"], m["eq_sem"], m["eq_raio"] = inteiro(tot), inteiro(sem), str(x["equipamentos"]["raio"])
    m["eq_esc_n"], m["eq_esc_sem"] = str(eq["Escola"]["n"]), str(eq["Escola"]["sem_arvore"])
    m["eq_hosp_n"], m["eq_hosp_sem"] = str(eq["Hospital"]["n"]), str(eq["Hospital"]["sem_arvore"])
    m["eq_abaixo10"] = str(sum(v["abaixo_10"] for v in eq.values()))
    m["n_casos"] = str(len(x["casos"]))
    from html import escape
    m["lista_casos"] = "<ul class=\"casos\">" + "".join(
        f'<li><a href="../casos/{escape(c["slug"])}/">{escape(c["titulo"])}</a> <span>{c["ano"]}</span></li>' for c in sorted(x["casos"], key=lambda c: -c["ano"])) + "</ul>"
    return m


def numeros_calor(c):
    """Números de `calor.json` (temperatura de superfície × copa, células de 90 m)."""
    if not c:
        return {}
    cl, st = c["classes"], c["estrato"]
    m = {"calor_c1": decimal(cl[0]["lst"], 1), "calor_c4": decimal(cl[-1]["lst"], 1), "calor_med": decimal(c["lst_mediana"], 1),
         "calor_p5": decimal(c["lst_p5"], 1), "calor_p95": decimal(c["lst_p95"], 1), "calor_n": inteiro(c["n_celulas"]),
         "calor_pub": decimal(abs(c["coef_10pp"]["publica"]), 1), "calor_priv": decimal(abs(c["coef_10pp"]["privada"]), 1),
         "calor_priv_sinal": "mais" if c["coef_10pp"]["privada"] > 0 else "menos",
         "calor_pouca": decimal(st["lst_pouca"], 1), "calor_muita": decimal(st["lst_muita"], 1),
         "calor_copa_pub": decimal(c["copa_publica_pct"], 1), "calor_copa_priv": decimal(c["copa_privada_pct"], 1),
         "calor_copa_tot": decimal(c["copa_total_pct"], 1), "calor_r2": decimal(c["r2"], 2)}
    m["calor_tab"] = '<table class="calor-tab"><thead><tr><th>Copa na célula</th><th>Células</th><th>Temperatura mediana</th></tr></thead><tbody>' + "".join(
        f'<tr><td>{"menos de 10" if r["de"] == 0 else str(r["de"]) + " a " + str(r["ate"]) if r["ate"] < 100 else str(r["de"]) + " ou mais"} %</td><td>{inteiro(r["n"])}</td><td>{decimal(r["lst"], 1)} °C</td></tr>' for r in cl) + "</tbody></table>"
    return m


def numeros_plano(ruas):
    """Números de `plano.json`: ruas nomeadas no Plano de Arborização, com a copa e o calor de hoje."""
    if not ruas:
        return {}
    from html import escape
    ordem = sorted(ruas, key=lambda r: (r["copa_pct"], -(r["lst"] or 0)))
    pior = ordem[0]
    quente = max(ruas, key=lambda r: r["lst"] or 0)
    sem = [r for r in ruas if r["copa_pct"] < 10]
    m = {"plano_n": str(len(ruas)), "plano_sem_n": str(len(sem)), "plano_km": decimal(sum(r["km"] for r in ruas), 1),
         "plano_quente": quente["rua"], "plano_quente_t": decimal(quente["lst"], 1), "plano_quente_c": decimal(quente["copa_pct"], 1),
         "plano_pior": pior["rua"], "plano_pior_c": decimal(pior["copa_pct"], 1)}
    m["plano_tab"] = '<table class="calor-tab plano-tab"><thead><tr><th>Rua</th><th>Km</th><th>Copa</th><th>Calor</th></tr></thead><tbody>' + "".join(
        f'<tr data-rua="{escape(r["rua"])}"><td>{escape(r["rua"])}</td><td>{decimal(r["km"], 1)}</td><td>{decimal(r["copa_pct"], 1)} %</td><td>{decimal(r["lst"], 1)} °C</td></tr>' for r in ordem) + "</tbody></table>"
    return m


def renderizar(d):
    if "extras" not in d:
        juntar_extras(d)
    t = (AQUI / "template.html").read_text(encoding="utf-8")
    m = numeros(d)
    t = re.sub(r"(\d) %", lambda x: x.group(1) + NBSP + "%", t)  # «30 %» nunca parte em fim de linha
    t = re.sub(r"\{\{(\w+)\}\}", lambda x: m[x.group(1)], t)           # KeyError = placeholder sem dado: falha alto
    dados = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    t = (t.replace("__NAV__", nav.get_nav("arvores/", depth=1, menu="barra", rodape="leitura",
                                          fontes="Câmara Municipal do Porto (arvoredo, árvores classificadas, Plano de Arborização), OpenStreetMap, CAOP 2025"))
         .replace("__CSS__", (AQUI / "atlas.css").read_text(encoding="utf-8"))
         .replace("__JS__", (AQUI / "atlas.js").read_text(encoding="utf-8"))
         .replace("__DADOS__", dados))
    return carto.aplicar_chave(t)


def juntar_extras(d):
    """Junta `saida/extras.json` (sem o mosaico das ruas, 1,3 MB, que só o mapa de copa usaria)."""
    f = AQUI / "saida" / "extras.json"
    if f.exists():
        x = json.loads(f.read_text(encoding="utf-8"))
        x["copa"].pop("ruas", None)
        d["extras"] = x
    c = AQUI / "saida" / "calor.json"
    if c.exists():
        d["calor"] = json.loads(c.read_text(encoding="utf-8"))
    fo = AQUI / "saida" / "fotos.json"
    if fo.exists():                                    # foto de rua (Mapillary) por árvore classificada: índice em d["classificadas"]
        for i, f in json.loads(fo.read_text(encoding="utf-8")).items():
            d["classificadas"][int(i)]["foto"] = f
    pl = AQUI / "saida" / "plano.json"
    if pl.exists():
        d["plano"] = json.loads(pl.read_text(encoding="utf-8"))
    return d


def main():
    d = json.loads((AQUI / "saida" / "dados.json").read_text(encoding="utf-8"))
    html = renderizar(d)
    saida = RAIZ / "arvores" / "index.html"
    saida.parent.mkdir(exist_ok=True)
    saida.write_text(html, encoding="utf-8")
    print(f"gravado {saida} ({saida.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
