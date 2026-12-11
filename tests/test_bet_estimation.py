from services.bets_write import _estimar_pontos_aposta_ergast
from services.classification_service import calculate_max_race_points


RULES = {
    "quantidade_fichas": 3,
    "fichas_por_piloto": 2,
    "qtd_minima_pilotos": 2,
    "pontos_posicoes": [25, 18, 15],
    "pontos_sprint_posicoes": [8, 7, 6],
    "pontos_11_colocado": 50,
    "penalidade_abandono": True,
    "pontos_penalidade": 10,
    "pontos_dobrada": True,
}

CONTEXT = {
    "tp": [{"n": "A", "p": 1}, {"n": "B", "p": 2}, {"n": "C", "p": 11}],
    "qg": {"a": 1, "b": 1},
    "rp5": {"a": [1, 2, 1], "b": [1, 2, 3], "c": [10, 11, 12]},
    "rp8": {"a": [1, 2, 1], "b": [1, 2, 3]},
    "hc": {"a": 1.5, "b": 2.5, "c": 11},
    "fr11": {"c": 0.15},
    "dnf": {"a": 0.1, "b": 0.2},
}


def test_estimate_assigns_each_scoring_position_only_once_and_respects_cap():
    result = _estimar_pontos_aposta_ergast(["A", "B"], [2, 1], "C", "Normal", RULES, CONTEXT)

    assert len(result["posicoes_estimadas"]) == len(set(result["posicoes_estimadas"]))
    assert result["teto_pontos"] == calculate_max_race_points(RULES, "Normal")
    assert 0 < result["pontos_estimados"] <= result["teto_pontos"]
    assert result["pontos_estimados"] == result["pontos_posicoes_projetados"]
    assert result["penalidade_abandono_estimada"] == 3.0
    assert 0 <= result["probabilidade_combinada"] <= 100


def test_sprint_estimate_uses_sprint_table_multiplier_and_sprint_cap():
    result = _estimar_pontos_aposta_ergast(["A", "B"], [2, 1], "C", "Sprint", RULES, CONTEXT)

    assert result["teto_pontos"] == calculate_max_race_points(RULES, "Sprint")
    assert 0 < result["pontos_estimados"] <= result["teto_pontos"]
    assert result["pontos_estimados"] == round(2 * result["pontos_posicoes_projetados"], 1)
    assert len(result["posicoes_estimadas"]) == len(set(result["posicoes_estimadas"]))
