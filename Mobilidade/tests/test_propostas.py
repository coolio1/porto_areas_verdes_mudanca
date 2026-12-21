"""Propostas de medidas: classificação do tipo de zona, medida, ganho, faixas do OSM e confiança."""
import datetime as dt
import sys
from pathlib import Path

import pandas as pd
import pytest

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI))

from analise import propostas as P  # noqa: E402


def test_faixas_sentido():
    assert P.faixas_sentido({"lanes": "2", "oneway": "yes"}, 1) == 2
    assert P.faixas_sentido({"lanes": "4"}, 1) == 2          # dois sentidos sem lanes:forward: total ÷ 2
    assert P.faixas_sentido({"lanes": "4", "lanes:forward": "3"}, 1) == 3
    assert P.faixas_sentido({"lanes": "4", "lanes:backward": "1"}, -1) == 1
    assert P.faixas_sentido({"lanes": "2", "junction": "roundabout"}, 1) == 2
    assert P.faixas_sentido({}, 1) is None
    assert P.faixas_sentido({"lanes": "x"}, 1) is None


def test_tipo_zona_ordem():
    assert P.tipo_zona(0.3, 0.6, True, 2) == "paragem"       # paragem vence rotunda e semáforo
    assert P.tipo_zona(0.3, 0.1, True, 2) == "rotunda"
    assert P.tipo_zona(0.9, 0.1, False, 2) == "semaforo"      # lenta o dia todo + semáforo
    assert P.tipo_zona(0.9, 0.1, False, 0) == "fixo"
    assert P.tipo_zona(0.4, 0.1, False, 3) == "transito"      # lenta só na ponta: trânsito, mesmo com semáforo
    assert P.tipo_zona(None, None, False, 0) == "indeterminado"   # sem rácio não há diagnóstico (antes dava «trânsito»)


def test_tipo_zona_indeterminado_se_o_intervalo_cruza_o_limiar():
    assert P.tipo_zona(0.6, 0.1, False, 0, ic=(0.5, 0.8)) == "indeterminado"
    assert P.tipo_zona(0.6, 0.1, False, 0, ic=(0.5, 0.65)) == "transito"
    assert P.tipo_zona(0.9, 0.1, False, 2, ic=(0.8, 1.0)) == "semaforo"


def test_racio_ic():
    dias = pd.Index([dt.date(2026, 11, d) for d in (9, 10, 12, 13)], name="dia")
    pont = pd.DataFrame({"soma": [80.0] * 4, "n": [10] * 4}, index=dias)      # 8 km/h
    resto = pd.DataFrame({"soma": [250.0] * 4, "n": [10] * 4}, index=dias)    # 25 km/h
    lo, hi = P.racio_ic(pont, resto)
    assert lo == hi == pytest.approx(0.32)
    assert P.racio_ic(pont.iloc[:2], resto.iloc[:2]) is None                  # < 3 dias


def test_medida_corredor_so_com_duas_faixas():
    assert P.medida_zona("transito", 0.0, 2)[0] == "corredor"
    assert P.medida_zona("transito", 0.0, 1)[0] == "sem_espaco"
    assert P.medida_zona("transito", 0.0, None)[0] == "corredor_verificar"
    assert P.medida_zona("transito", 0.6, 3)[0] == "ja_tem"
    assert P.medida_zona("transito", 0.0, 3, bus_osm=True)[0] == "ja_tem"
    assert P.medida_zona("transito", 0.0, 3, rapida=True)[0] == "via_rapida"   # acesso de ponte (Via Panorâmica)
    assert P.medida_zona("semaforo", 0.0, 3)[0] == "semaforo"
    assert P.medida_zona("paragem", 0.0, 3)[0] == "paragem"
    assert P.medida_zona("indeterminado", 0.0, 3)[0] == "indeterminado"


def test_faixas_da_zona_usam_o_minimo_e_assinalam_falhas():
    tags = {1: {"lanes": "2", "oneway": "yes"}, 2: {"lanes": "6"}, 3: {}}
    assert P.faixas_zona(tags, [(1, 1), (2, 1)]) == (2, False)           # mínimo (1 → 2; 2 → 3)
    assert P.faixas_zona(tags, [(2, 1), (3, 1)]) == (3, True)            # a via 3 não diz
    assert P.faixas_zona(tags, [(3, 1)]) == (None, True)


def test_etiquetas_osm_de_faixa_bus_e_estacionamento():
    assert P.tem_faixa_bus_osm({"lanes:bus": "1"}) and P.tem_faixa_bus_osm({"busway": "lane"}) and P.tem_faixa_bus_osm({"psv:lanes:forward": "x"})
    assert not P.tem_faixa_bus_osm({"busway": "no", "lanes": "2"})
    assert P.estaciona_na_rua({"parking:both": "lane"}) and not P.estaciona_na_rua({"parking:both": "no"})


def test_ganho_nunca_passa_a_velocidade_entre_pontas():
    linhas = [(200.0, 5.0, 20.0)]
    g_livre = P.ganho_min_h(linhas, 20.0, None)
    g_cap = P.ganho_min_h(linhas, 20.0, 10.0)
    assert g_cap < g_livre
    assert abs(g_cap - 20.0 * (200 / (5 / 3.6) - 200 / (10 / 3.6)) / 60) < 1e-9
    assert P.ganho_min_h(linhas, 0.0, None) == 0.0            # sem vantagem medida: sem ganho
    assert P.ganho_min_h(linhas, -3.0, None) == 0.0


def test_vantagem_do_corredor_rua_a_rua():
    d = pd.DataFrame({"nome": ["A"] * 8 + ["B"] * 8 + ["C"] * 3 + [""] * 8,
                      "grupo": (["com"] * 4 + ["sem"] * 4) * 2 + ["com", "sem", "sem"] + ["com"] * 4 + ["sem"] * 4,
                      "v": [14.0] * 4 + [10.0] * 4 + [9.0] * 4 + [12.0] * 4 + [20, 5, 5] + [30.0] * 4 + [1.0] * 4})
    assert sorted(P.vantagem_corredor(d)) == [-3.0, 4.0]       # rua C (poucos troços) e a rua sem nome ficam de fora
    assert P.vantagem_corredor(d[d.grupo == "com"]) == []


def test_confianca_alta_exige_dias_do_proprio_troco():
    assert P.confianca(4, 4, 5, 500) == "média"                # 4 dias observados: no máximo média
    assert P.confianca(12, 12, 5, 500) == "alta"
    assert P.confianca(9, 12, 5, 500) == "média"
    assert P.confianca(1, 4, 5, 500) == "baixa"
    assert P.confianca(5, 5, 5, 500) == "média"                # 5 de 5 dias nunca é «alta» (era o caso da Rua Formosa)


def test_contra_sentido_do_oneway():
    assert P.contra_sentido({"oneway": "yes"}, -1) and not P.contra_sentido({"oneway": "yes"}, 1)
    assert P.contra_sentido({"oneway": "-1"}, 1) and not P.contra_sentido({"oneway": "-1"}, -1)
    assert P.contra_sentido({"junction": "roundabout"}, -1)
    assert not P.contra_sentido({}, -1) and not P.contra_sentido({"oneway": "no"}, -1)


def test_feriados_do_porto():
    f = P.feriados(2026)
    assert dt.date(2026, 12, 1) in f and dt.date(2026, 12, 8) in f and dt.date(2026, 6, 24) in f
    assert dt.date(2026, 4, 3) in f and dt.date(2026, 4, 5) in f and dt.date(2026, 6, 4) in f   # Sexta-feira Santa, Páscoa, Corpo de Deus
    assert dt.date(2026, 12, 2) not in f


def _leituras(dia, n, hora):
    return pd.DataFrame({"dia": [dia] * n, "hora": [hora] * n, "tipo_dia": ["util"] * n})


def test_tira_feriado_e_dia_parcial():
    dias = [dt.date(2026, 11, d) for d in (9, 10, 12, 16)] + [dt.date(2026, 12, 1)]
    partes = [_leituras(d, 100, h) for d in dias for h in (8, 18, 12)]
    partes.append(_leituras(dt.date(2026, 11, 26), 100, 8))            # só tem manhã
    ub = pd.concat(partes, ignore_index=True)
    ub, excl = P.sem_dias_atipicos(ub)
    assert excl == {dt.date(2026, 12, 1): "feriado", dt.date(2026, 11, 26): "dia parcial"}
    assert set(ub.dia) == {dt.date(2026, 11, d) for d in (9, 10, 12, 16)}


# ---------- calcular() de ponta a ponta, com uma rede sintética ----------
DIAS_OK = [dt.date(2026, 11, d) for d in (9, 10, 12, 13, 16, 17, 18, 19)]


def _rede(tmp_path):
    import json

    import numpy as np

    from velocidade import geo, linhas
    from velocidade.osm import Rota, Via

    def via(way_id, nome, p0, p1, nodes):
        xs, ys = np.linspace(p0[0], p1[0], len(nodes)), np.linspace(p0[1], p1[1], len(nodes))
        return Via(way_id, nome, np.array([(-8.6 + x / geo.KX, 41.15 + y / geo.KY) for x, y in zip(xs, ys)]), nodes)
    x = via(1, "Rua X", (0, 0), (1000, 0), list(range(10, 21)))            # 5 troços de 200 m: 1:0 … 1:4
    g = via(2, "Rua Fantasma", (0, 500), (400, 500), [30, 31, 32, 33, 34])  # sentido único
    t = linhas.dividir([Rota(1, "205", [x, g])])
    osm = tmp_path / "osm"
    osm.mkdir()
    (osm / "rotas.json").write_text(json.dumps({"elements": [
        {"type": "way", "id": 1, "tags": {"lanes": "4", "highway": "primary"}},
        {"type": "way", "id": 2, "tags": {"lanes": "2", "oneway": "yes"}}]}), encoding="utf-8")
    info = pd.DataFrame({"f_com": 0.0, "perto": False, "km": 1.0, "grupo": "sem", "nome": t.nome.to_numpy()}, index=t.index)
    return t, info


def _ub(dias, lentos, rapidos=(), kmh_lento=8.0, dir_lento=None):
    linhas_ = []
    for dia in dias:
        for tid in list(lentos) + list(rapidos):
            lento = tid in lentos
            for hora in (17, 18, 19, 12):
                if hora == 12 and not lento and tid not in rapidos:
                    continue
                for v, lin in (("a", "205"), ("b", "206"), ("c", "205")):
                    for k in (0, 1):
                        linhas_.append({"troco_id": tid, "dir": (dir_lento or {}).get(tid, 1), "espera": False, "linha": lin, "veiculo": v,
                                        "viagem": f"{lin}-{hora}-{k}", "dia": dia, "hora": hora, "tipo_dia": "util",
                                        "kmh": (kmh_lento if hora != 12 else 25.0) if lento else 25.0})
    return pd.DataFrame(linhas_)


def test_calcular_zona_por_eixo_com_ponte_e_filtros(tmp_path):
    t, info = _rede(tmp_path)
    lentos = ["1:0", "1:1", "1:3", "2:0"]                                  # o 1:2 (rápido) faz de ponte entre 1:1 e 1:3; 2:0 é o par-fantasma
    ub = _ub(DIAS_OK, lentos, rapidos=["1:2", "1:4"], dir_lento={"2:0": -1})
    feriado = _ub([dt.date(2026, 12, 1)], lentos, rapidos=["1:2", "1:4"], kmh_lento=40.0)   # feriado: nível de sábado
    r = P.calcular(pd.concat([ub, feriado], ignore_index=True), t, info, tmp_path, [(0, 6)])
    assert r["dias_excluidos"] == {"2026-12-01": "feriado"}
    assert r["descartados"]["contra_sentido"] >= 1                         # o sentido contrário da via de sentido único
    assert len(r["zonas"]) == 1                                            # a Rua Fantasma não forma zona (200 m < 300 m e fantasma)
    z = r["zonas"][0]
    assert z["rua"] == "Rua X" and z["ext_m"] == 1000 - 200                # 1:0, 1:1, 1:2 (ponte), 1:3
    assert len(z["tracado"]) == 4
    assert z["dias_obs"] == 8 and z["conf"] == "média"                     # 8 dias: nunca «alta»
    assert z["tipo"] == "transito" and z["medida"] == "corredor" and z["faixas"] == 2
    assert z["racio_ic"] is not None and z["ganho"] is None                # sem ruas com e sem corredor: sem número de ganho
    assert z["perdido"] == pytest.approx(z["perdido_pm"]) and z["perdido_am"] == 0


def test_calcular_sem_rácio_fica_indeterminado(tmp_path):
    t, info = _rede(tmp_path)
    ub = _ub(DIAS_OK, ["1:0", "1:1"]).query("hora != 12")                    # sem leituras entre pontas
    r = P.calcular(ub, t, info, tmp_path, [(0, 6)])
    assert [z["tipo"] for z in r["zonas"]] == ["indeterminado"] and r["zonas"][0]["medida"] == "indeterminado"


def test_calcular_uma_faixa_conhecida_chega_para_dizer_sem_espaco(tmp_path):
    import json
    t, info = _rede(tmp_path)
    (tmp_path / "osm" / "rotas.json").write_text(json.dumps({"elements": [
        {"type": "way", "id": 1, "tags": {"lanes": "2", "highway": "primary"}}]}), encoding="utf-8")   # 1 faixa por sentido; a via 2 nem existe
    r = P.calcular(_ub(DIAS_OK, ["1:0", "1:1"], rapidos=["1:2"]), t, info, tmp_path, [(0, 6)])
    assert r["zonas"][0]["medida"] == "sem_espaco" and r["zonas"][0]["faixas"] == 1
