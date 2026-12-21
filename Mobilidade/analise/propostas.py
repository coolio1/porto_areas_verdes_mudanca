"""Propostas de medidas para as zonas mais lentas da rede (hipóteses a validar, não um estudo de tráfego).

Passos: (1) só entram troços críticos (< 14 km/h) em ≥ 75 % dos dias, com ≥ 2 linhas e ≥ 50 leituras; (2) juntam-se os troços ligados
entre si numa zona de ≥ 300 m; (3) cada zona recebe um tipo provável (trânsito de ponta, tempo na paragem, rotunda, semáforo ou
atraso fixo) pelos sinais que os dados permitem ver; (4) o tipo dá a medida: corredor BUS só onde o problema é trânsito de ponta
e o OSM indica ≥ 2 faixas por sentido; (5) o ganho de um corredor estima-se com a velocidade dos troços que já têm corredor.
Dados que NÃO temos: contagens de carros, passageiros, largura real da rua, estacionamento; por isso o custo para o resto do
trânsito fica «sem dados».
"""
import datetime as dt
import json
import math
from pathlib import Path

from dateutil.easter import easter

import numpy as np
import pandas as pd
import shapely

from velocidade import geo, trocos

MIN_ESTAB, MIN_LEIT, MIN_LINHAS, MIN_DIAS, MIN_EXT_M = 0.75, 50, 2, 3, 300.0
RACIO_FIXO = 0.7          # velocidade na ponta ÷ fora da ponta: ≥ 0,7 = lenta o dia todo (atraso fixo), < 0,7 = trânsito de ponta
PARAGEM_PCT = 0.5         # ≥ 50 % das leituras paradas ficam a < 40 m de uma paragem = tempo na paragem
SEMAFORO_M = 30.0
DIAS_PARA_ALTA = 10       # «confiança alta» só com ≥ 10 dias observados no próprio troço
MIN_PH = 4.0              # passagens/h mínimas de um troço-sentido (abaixo disso é ruído: autocarros em contramão, desvios)
V_PISO = 2.0              # km/h: um troço-sentido a < 2 km/h médios não é trânsito, é um autocarro parado ou mal colado
MIN_FRAC_DIA = 0.5        # um dia com menos de metade das leituras do dia mediano (em qualquer das janelas) é dia parcial
FERIADOS_FIXOS = {(1, 1), (25, 4), (1, 5), (10, 6), (24, 6), (15, 8), (5, 10), (1, 11), (1, 12), (8, 12), (25, 12)}  # (dia, mês); 24 Jun = S. João (Porto)
MAX_ZONAS = 15
MIN_RUA_PAR, MIN_RUAS_GANHO = 4, 5    # troços de cada lado numa rua, e ruas com os dois lados, para estimar a vantagem de um corredor
BOOT = 200                # reamostragens de dias para o intervalo do rácio
VIAS_RAPIDAS = {"motorway", "motorway_link", "trunk", "trunk_link"}
PERIODOS = {"am": (7, 9), "pm": (17, 19)}
RESTO = (10, 15)
SEMAFOROS = "semaforos_cmp.geojson"   # Câmara do Porto, dados abertos (CC0): dadosabertos.cm-porto.pt/dataset/sistema-de-gestao-de-trafego-semaforos


def faixas_sentido(tags: dict, d: int):
    """Faixas por sentido segundo o OSM (None se desconhecido). Em vias de dois sentidos sem `lanes:forward/backward`, o total ÷ 2."""
    def num(s):
        try:
            return float(str(s).split(";")[0])
        except ValueError:
            return None
    if d == 1 and "lanes:forward" in tags:
        return num(tags["lanes:forward"])
    if d == -1 and "lanes:backward" in tags:
        return num(tags["lanes:backward"])
    n = num(tags["lanes"]) if "lanes" in tags else None
    if n is None:
        return None
    return n if tags.get("oneway") in ("yes", "-1", "true", "1") or tags.get("junction") == "roundabout" else n / 2


def feriados(ano: int) -> set:
    """Feriados do Porto num ano: fixos, Sexta-feira Santa, Páscoa e Corpo de Deus (Páscoa + 60 dias)."""
    p = easter(ano)
    return {dt.date(ano, m, d) for d, m in FERIADOS_FIXOS} | {p - dt.timedelta(days=2), p, p + dt.timedelta(days=60)}


def sem_dias_atipicos(ub: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Tira os feriados e os dias parciais dos dias úteis (um feriado anda ao nível de um sábado; um dia parcial falsifica a ponta).
    Devolve as leituras que ficam e `{dia: motivo}` dos dias úteis excluídos."""
    u = ub[ub.tipo_dia == "util"]
    janelas = list(PERIODOS.values()) + [RESTO]
    cont = pd.DataFrame({i: u[u.hora.between(*j)].groupby("dia").size() for i, j in enumerate(janelas)}).reindex(u.dia.unique()).fillna(0)
    ref = cont.median()
    excl = {}
    for d, r in cont.iterrows():
        if d in feriados(d.year):
            excl[d] = "feriado"
        elif (r < MIN_FRAC_DIA * ref).any():
            excl[d] = "dia parcial"
    return ub[~ub.dia.isin(set(excl))], excl


def contra_sentido(tags: dict, d: int) -> bool:
    """True se o sentido `d` (±1, relativo à via) vai contra o sentido único do OSM: não há autocarros reais nesse par."""
    if tags.get("junction") == "roundabout" or tags.get("oneway") in ("yes", "true", "1"):
        return d == -1
    return tags.get("oneway") == "-1" and d == 1


def racio_ic(pont: pd.DataFrame, resto: pd.DataFrame, b: int = BOOT, seed: int = 0):
    """Intervalo de 95 % do rácio ponta ÷ entre pontas, reamostrando dias. `pont` e `resto`: índice `dia`, colunas `soma` (Σ km/h) e `n`.
    None com menos de 3 dias em comum."""
    dias = sorted(set(pont.index) & set(resto.index))
    if len(dias) < 3:
        return None
    sp, np_, sr, nr = (pont.loc[dias].soma.to_numpy(), pont.loc[dias].n.to_numpy(), resto.loc[dias].soma.to_numpy(), resto.loc[dias].n.to_numpy())
    rng = np.random.default_rng(seed)
    r = []
    for _ in range(b):
        k = rng.integers(0, len(dias), len(dias))
        r.append((sp[k].sum() / np_[k].sum()) / (sr[k].sum() / nr[k].sum()))
    return float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


def tipo_zona(racio, pct_paragem, rotunda: bool, semaforos: int, ic=None) -> str:
    """Tipo provável do bloqueio (hipótese). Ordem: paragem > rotunda > lenta o dia todo > trânsito de ponta.
    Sem rácio, ou com o intervalo do rácio a cruzar o limiar, não há diagnóstico: «indeterminado»."""
    if pct_paragem is not None and pct_paragem >= PARAGEM_PCT:
        return "paragem"
    if rotunda:
        return "rotunda"
    if racio is None or (ic is not None and ic[0] <= RACIO_FIXO <= ic[1]):
        return "indeterminado"
    if racio >= RACIO_FIXO:
        return "semaforo" if semaforos > 0 else "fixo"
    return "transito"


def medida_zona(tipo: str, com_frac: float, faixas, rapida: bool = False, bus_osm: bool = False) -> tuple[str, str]:
    """(código, texto) da medida proposta."""
    if tipo == "transito":
        if rapida:
            return "via_rapida", "Via rápida ou acesso a ponte: corredor BUS não se aplica; ver a rampa e o acesso"
        if com_frac >= 0.5:
            return "ja_tem", "Já tem corredor BUS (segundo a Câmara do Porto) e continua lento na ponta: ver se é respeitado e o que acontece nos cruzamentos"
        if bus_osm:
            return "ja_tem", "Já tem faixa BUS (segundo o OpenStreetMap; não consta dos dados da Câmara) e continua lento na ponta: ver se é respeitada e o que acontece nos cruzamentos"
        if faixas is None:
            return "corredor_verificar", "Hipótese: corredor BUS, por verificar (o OpenStreetMap não diz quantas faixas tem em todo o troço)"
        if faixas >= 2:
            return "corredor", "Hipótese: corredor BUS"
        return "sem_espaco", "Uma só faixa por sentido: sem espaço para corredor; ver no local a prioridade semafórica e o estacionamento, se os houver"
    return {"paragem": ("paragem", "Rever a paragem (baía ou paragem fora da faixa)"),
            "rotunda": ("rotunda", "Rever a rotunda (prioridade ao autocarro)"),
            "semaforo": ("semaforo", "Prioridade semafórica ou avanço do autocarro no semáforo"),
            "fixo": ("fixo", "Atraso o dia todo sem causa visível nos dados: ver no local"),
            "indeterminado": ("indeterminado", "Sem diagnóstico fiável nos dados: ver no local antes de escolher a medida")}[tipo]


def ganho_min_h(linhas: list, delta_kmh: float, cap_kmh) -> float:
    """Minutos de autocarro poupados por hora se cada troço ganhasse `delta_kmh`: Σ ph × comp × (1/v − 1/(v+Δ)).
    `linhas` = [(comp_m, v_kmh, ph)]. A nova velocidade nunca passa a do próprio troço fora da ponta (`cap_kmh`)."""
    tot = 0.0
    for comp, v, ph in linhas:
        v = max(v, V_PISO)
        vt = v + delta_kmh
        if cap_kmh:
            vt = min(vt, cap_kmh)
        if vt > v:
            tot += ph * (comp / (v / 3.6) - comp / (vt / 3.6)) / 60
    return tot


def vantagem_corredor(d: pd.DataFrame) -> list:
    """Diferença de velocidade (km/h), rua a rua, entre os troços com e sem corredor. `d`: colunas `nome`, `grupo`, `v`.
    Só entram ruas com ≥ 4 troços de cada lado: a rua é a unidade, e a comparação é entre vizinhos."""
    cs = d[d.grupo.isin(["com", "sem"]) & d.nome.astype(bool)].groupby(["nome", "grupo"]).v.agg(["mean", "size"]).unstack()
    if cs.empty or ("size", "com") not in cs.columns or ("size", "sem") not in cs.columns:
        return []
    ok = (cs[("size", "com")] >= MIN_RUA_PAR) & (cs[("size", "sem")] >= MIN_RUA_PAR)
    return [float(x) for x in (cs[("mean", "com")] - cs[("mean", "sem")])[ok]]


def faixas_zona(tags: dict, pares: list):
    """(mínimo de faixas por sentido ao longo da zona, se faltou o dado em algum troço). `pares` = [(way_id, dir)]."""
    f = [faixas_sentido(tags.get(w, {}), d) for w, d in pares]
    conhecidas = [x for x in f if x is not None]
    return (min(conhecidas) if conhecidas else None), len(conhecidas) < len(f)


def tem_faixa_bus_osm(tags: dict) -> bool:
    return any(k.startswith(("lanes:bus", "lanes:psv", "bus:lanes", "psv:lanes")) or (k == "busway" and v != "no") for k, v in tags.items())


def estaciona_na_rua(tags: dict) -> bool:
    return any(k.startswith("parking:") and str(v) not in ("no", "none", "separate") for k, v in tags.items())


def confianca(dias_crit: int, dias_obs: int, linhas: int, n: int) -> str:
    """`dias_*` são os do pior troço da zona: a confiança não pode vir dos dias da recolha inteira."""
    if dias_obs >= DIAS_PARA_ALTA and dias_crit == dias_obs and linhas >= 3 and n >= 200:
        return "alta"
    return "média" if dias_obs >= 3 and dias_crit / max(1, dias_obs) >= MIN_ESTAB and linhas >= MIN_LINHAS and n >= 100 else "baixa"


def _tags_vias(pasta_osm: Path) -> dict:
    f = pasta_osm / "rotas.json"
    if not f.exists():
        return {}
    return {e["id"]: e.get("tags", {}) for e in json.loads(f.read_text(encoding="utf-8")).get("elements", []) if e.get("type") == "way"}


def _semaforos(caminho: Path):
    if not caminho.exists():
        return None
    fs = [f for f in json.loads(caminho.read_text(encoding="utf-8"))["features"] if f.get("geometry")]
    xy = geo.xy([f["geometry"]["coordinates"][0] for f in fs], [f["geometry"]["coordinates"][1] for f in fs])
    inst = np.array([f["properties"].get("traffic_signal_installation_number") for f in fs])
    return shapely.STRtree(shapely.points(xy)), inst


def zonas_por_eixo(robustos: set, t: pd.DataFrame) -> list:
    """Zonas = troços robustos ligados por nós partilhados ao longo do mesmo eixo (mesmo nome; sem nome, a mesma via OSM).
    Um único troço não robusto entre dois robustos do mesmo eixo faz de ponte (conta na extensão, não no tempo perdido).
    Devolve `[(robustos, pontes)]`."""
    eixo = {i: t.nome[i] or ("via", t.way_id[i]) for i in t.index}
    por_no: dict = {}
    for i in t.index:
        for n in t.nos[i]:
            por_no.setdefault(n, []).append(i)
    viz = lambda i: {j for n in t.nos[i] for j in por_no[n] if j != i and eixo[j] == eixo[i]}  # noqa: E731
    pai = {i: i for i in robustos}

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    pontes = []
    for r in robustos:
        for n in viz(r):
            if n in robustos:
                pai[raiz(r)] = raiz(n)
            else:
                for r2 in viz(n):
                    if r2 != r and r2 in robustos:
                        pai[raiz(r)] = raiz(r2)
                        pontes.append((r, n))
    comp: dict = {}
    for i in robustos:
        comp.setdefault(raiz(i), ([], set()))[0].append(i)
    for r, n in pontes:
        comp[raiz(r)][1].add(n)
    return [(sorted(c), sorted(b)) for c, b in comp.values()]


def _soma_dia(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby("dia").kmh.agg(soma="sum", n="size")


def _so_pares(df: pd.DataFrame, pares: set) -> pd.DataFrame:
    return df[[(a, b) in pares for a, b in zip(df.troco_id, df.dir)]]


def calcular(ub: pd.DataFrame, t: pd.DataFrame, info: pd.DataFrame, pasta_dados: Path, aneis_km: list) -> dict:
    """`ub`: leituras coladas (dias típicos), `info`: grupo/f_com/perto/km/nome por troço (de `agregar._classificar_corredores`)."""
    ub, excluidos = sem_dias_atipicos(ub)
    x = ub[(ub.tipo_dia == "util") & ub.troco_id.notna()]
    mov = x[~x.espera]
    dias_uteis = int(x.dia.nunique())
    tags = _tags_vias(Path(pasta_dados) / "osm")
    ag, por_dia, nlin = {}, {}, {}
    for p, (h0, h1) in PERIODOS.items():
        ag[p] = trocos.agregar(ub, t, p, "util")
        y = mov[mov.hora.between(h0, h1)]
        g = y.groupby(["troco_id", "dir", "dia"]).kmh.agg(["mean", "size"]).reset_index()
        por_dia[p] = g[g["size"] >= 5]
        nlin[p] = y.groupby(["troco_id", "dir"]).linha.nunique().rename("nlinhas")
    rob = []
    for p, a in ag.items():
        c = trocos.criticos(a)
        g = por_dia[p].assign(c=lambda d: d["mean"] < trocos.LIMIAR_KMH)
        est = g.groupby(["troco_id", "dir"]).c.agg(dias_obs="size", dias_crit="sum").reset_index()
        c = c.merge(est, on=["troco_id", "dir"]).merge(nlin[p].reset_index(), on=["troco_id", "dir"]).assign(per=p)
        c = c[(c.dias_obs >= MIN_DIAS) & (c.dias_crit >= MIN_ESTAB * c.dias_obs) & (c.n >= MIN_LEIT) & (c.nlinhas >= MIN_LINHAS)]
        rob.append(c)
    rob = pd.concat(rob, ignore_index=True)
    antes = int(rob.drop_duplicates(["troco_id", "dir"]).shape[0])      # troços-sentido críticos, antes de tirar os pares sem sentido
    contra = np.array([contra_sentido(tags.get(t.way_id[i], {}), int(d)) for i, d in zip(rob.troco_id, rob.dir)], dtype=bool)
    fraco = ((rob.ph < MIN_PH) | (rob.v < V_PISO)).to_numpy()
    rob = rob[~(contra | fraco)]
    ate = {"dias_uteis": dias_uteis, "dias_excluidos": {d.isoformat(): m for d, m in sorted(excluidos.items())},
           "descartados": {"contra_sentido": int(contra.sum()), "pouco_fiaveis": int((fraco & ~contra).sum()), "de": int(antes)}}
    if rob.empty:
        return {"zonas": [], **ate}
    sem = _semaforos(Path(pasta_dados) / SEMAFOROS)
    vantagem = {p: vantagem_corredor(ag[p].join(info[["grupo", "nome"]], on="troco_id")) for p in ag}
    zonas = []
    for comp, pontes in zonas_por_eixo(set(rob.troco_id), t):
        ids = comp + pontes
        ext = float(t.comprimento_m[ids].sum())
        if ext < MIN_EXT_M:
            continue
        rz = rob[rob.troco_id.isin(comp)]
        perdido_p = rz.groupby("per").perdido.sum()
        p = perdido_p.idxmax()
        rp = rz[rz.per == p]
        h0, h1 = PERIODOS[p]
        nome_z = trocos.marcadores(rz[["troco_id", "dir", "perdido", "v"]], t, maximo=1)[0]
        v_pont = float(np.average(rp.v, weights=rp.n))
        pares = set(zip(rp.troco_id, rp.dir))
        base = x[x.troco_id.isin(ids)]
        resto = _so_pares(mov[mov.troco_id.isin(ids) & mov.hora.between(*RESTO)], pares)
        v_resto = float(resto.kmh.mean()) if len(resto) >= 30 else None
        ponta = _so_pares(mov[mov.troco_id.isin(ids) & mov.hora.between(h0, h1)], pares)
        ic = racio_ic(_soma_dia(ponta), _soma_dia(resto)) if v_resto else None
        parados = base[base.hora.between(h0, h1) & (base.kmh <= 2)]
        pct_par = float(parados.esp_par.mean()) if len(parados) >= 20 and "esp_par" in parados else None
        pior = rp.loc[rp.perdido.idxmax()]
        tz = [tags.get(t.way_id[i], {}) for i in ids]
        rotunda = any(g.get("junction") == "roundabout" for g in tz)
        rapida = any(g.get("highway") in VIAS_RAPIDAS for g in tz)
        bus_osm = any(tem_faixa_bus_osm(g) for g in tz)
        larg = []
        for g in tz:
            try:
                larg.append(float(str(g["width"]).split(";")[0]))
            except (KeyError, ValueError):
                pass
        ni = 0
        if sem:
            ni = len({sem[1][k] for k in sem[0].query(shapely.union_all(list(t.geom[ids])), predicate="dwithin", distance=SEMAFORO_M)})
        faixas, parcial = faixas_zona(tags, [(t.way_id[i], int(d)) for i, d in pares])
        com_frac = float((info.f_com[ids] >= 0.6).mean())
        racio = v_pont / v_resto if v_resto else None
        tipo = tipo_zona(racio, pct_par, rotunda, ni, ic)
        # dado em falta nalgum troço: só impede dizer «há espaço»; um mínimo conhecido de 1 faixa já chega para dizer «não há»
        cod, txt = medida_zona(tipo, com_frac, faixas if faixas is not None and (not parcial or faixas < 2) else None, rapida, bus_osm)
        lins = base[base.hora.between(h0, h1)].linha.astype(str).value_counts()
        z_out = {"rua": nome_z["rua"], "cruzamento": nome_z["cruzamento"], "ext_m": round(ext), "per": p,
                 "perdido": round(float(perdido_p.sum()), 1), "perdido_am": round(float(perdido_p.get("am", 0.0)), 1),
                 "perdido_pm": round(float(perdido_p.get("pm", 0.0)), 1),
                 "v": round(v_pont, 1), "v_resto": round(v_resto, 1) if v_resto else None, "racio": round(racio, 2) if racio else None,
                 "racio_ic": [round(ic[0], 2), round(ic[1], 2)] if ic else None,
                 "pct_paragem": round(pct_par * 100) if pct_par is not None else None, "semaforos": ni, "rotunda": rotunda,
                 "faixas": faixas, "faixas_parcial": parcial, "largura_m": min(larg) if larg else None,
                 "estacionamento": any(estaciona_na_rua(g) for g in tz), "faixa_bus_osm": bus_osm, "via_rapida": rapida,
                 "liga_corredor": bool((info.perto[ids] & (info.f_com[ids] < 0.6)).any()),
                 "com_frac": round(com_frac, 2), "tipo": tipo, "medida": cod, "medida_txt": txt,
                 "alternativa": f"Em alternativa, mais barata: prioridade semafórica ({ni} {'semáforo' if ni == 1 else 'semáforos'} na zona)" if tipo == "transito" and ni > 0 and cod in ("corredor", "corredor_verificar") else None,
                 "linhas": list(lins.index[:8]), "n_linhas": int(len(lins)), "ph": round(float(rp.ph.mean()), 1), "n": int(rp.n.sum()),
                 "dias_crit": int(pior.dias_crit), "dias_obs": int(pior.dias_obs),
                 "conf": confianca(int(pior.dias_crit), int(pior.dias_obs), int(len(lins)), int(rp.n.sum())),
                 "km": round(float(info.km[ids].mean()), 1), "tracado": [[[round(a, 5), round(b, 5)] for a, b in t.latlon[i]] for i in ids],
                 "ganho": None}
        if cod in ("corredor", "corredor_verificar") and len(vantagem[p]) >= MIN_RUAS_GANHO:
            d = vantagem[p]
            med, p75 = float(np.median(d)), float(np.percentile(d, 75))
            ln = [(float(t.comprimento_m[r.troco_id]), float(r.v), float(r.ph)) for r in rp.itertuples()]
            z_out["ganho"] = {"lo": 0.0, "c": round(ganho_min_h(ln, max(0.0, med), v_resto), 1), "hi": round(ganho_min_h(ln, max(0.0, p75), v_resto), 1),
                              "delta_c": round(med, 1), "delta_hi": round(p75, 1), "n_ruas": len(d), "sem_vantagem": med <= 0}
        zonas.append(z_out)
    zonas = sorted(zonas, key=lambda d: -d["perdido"])[:MAX_ZONAS]
    for i, d in enumerate(zonas, 1):
        d["rank"] = i
    cont = lambda k: sum(1 for d in zonas if d["medida"] == k)  # noqa: E731
    return {"zonas": zonas, **ate, "n_robustos": int(rob.drop_duplicates(["troco_id", "dir"]).shape[0]),
            "resumo": {k: cont(k) for k in ("corredor", "corredor_verificar", "ja_tem", "sem_espaco", "via_rapida", "semaforo", "rotunda", "paragem", "fixo", "indeterminado")},
            "perdido_zonas": round(sum(d["perdido"] for d in zonas), 1),
            "perdido_total": round(float(sum(a.perdido.sum() for a in ag.values())), 1), "semaforos": bool(sem), "osm_tags": bool(tags)}
