from unittest.mock import patch

import pandas as pd

from services.classification_service import build_classification, calculate_max_race_points, calculate_totals, classification_for_race, render_classification_png
from utils.ttl_cache import clear_all_caches


def test_total_valido_preserves_canonical_formula():
    clear_all_caches("classificacao")

    assert calculate_totals(300, 150, 100, 80, 40)["valid_total"] == 590


def test_maximum_race_points_comes_from_active_rule():
    rules = {
        "quantidade_fichas": 15,
        "fichas_por_piloto": 5,
        "qtd_minima_pilotos": 5,
        "pontos_posicoes": [25, 18, 15, 12, 10],
        "pontos_11_colocado": 50,
        "pontos_dobrada": False,
    }
    assert calculate_max_race_points(rules) == 332
    assert calculate_max_race_points({**rules, "pontos_dobrada": True}, "Normal") == 332
    assert calculate_max_race_points({**rules, "pontos_dobrada": True}, "Sprint") == 664


def test_maximum_sprint_points_uses_sprint_position_table_even_without_special_composition():
    rules = {
        "quantidade_fichas": 15,
        "fichas_por_piloto": 5,
        "qtd_minima_pilotos": 5,
        "pontos_posicoes": [25, 18, 15, 12, 10, 8, 6, 4, 2, 1],
        "pontos_sprint_posicoes": [8, 7, 6, 5, 4, 3, 2, 1],
        "pontos_11_colocado": 50,
        "regra_sprint": False,
        "pontos_dobrada": True,
    }

    assert calculate_max_race_points(rules, "Sprint") == 304


def test_classification_png_is_generated():
    image = render_classification_png({"season": "2026", "entries": []})
    assert image.read(8) == b"\x89PNG\r\n\x1a\n"


def test_classification_png_adds_difference_column_without_changing_other_columns():
    from matplotlib.axes import Axes

    snapshot = {
        "season": "2026",
        "entries": [
            {
                "position": 1,
                "participant": "Ana",
                "total": 300.0,
                "champion_bonus": 0.0,
                "vice_bonus": 0.0,
                "team_bonus": 0.0,
                "discard": 20.0,
                "valid_total": 280.0,
                "difference": 0.0,
                "movement": None,
            },
            {
                "position": 2,
                "participant": "Beto",
                "total": 250.0,
                "champion_bonus": 0.0,
                "vice_bonus": 0.0,
                "team_bonus": 0.0,
                "discard": 10.0,
                "valid_total": 240.0,
                "difference": 40.0,
                "movement": 1,
            },
        ],
    }
    original_table = Axes.table
    with patch.object(
        Axes,
        "table",
        autospec=True,
        side_effect=lambda axis, *args, **kwargs: original_table(axis, *args, **kwargs),
    ) as table:
        image = render_classification_png(snapshot)

    assert image.read(8) == b"\x89PNG\r\n\x1a\n"
    assert table.call_args.kwargs["colLabels"] == [
        "Pos.", "Participante", "Total", "Bônus", "Descarte", "Total válido", "Diferença", "Mov."
    ]
    assert table.call_args.kwargs["cellText"] == [
        [1, "Ana", "300,00", "0,00", "20,00", "280,00", "—", "Novo"],
        [2, "Beto", "250,00", "0,00", "10,00", "240,00", "40,00", "↑ 1"],
    ]


def test_classification_orders_by_valid_total_and_applies_discard_once():
    clear_all_caches("classificacao")
    users = pd.DataFrame([
        {"id": 1, "nome": "Ana", "perfil": "participante"},
        {"id": 2, "nome": "Beto", "perfil": "participante"},
    ])
    races = pd.DataFrame([{"id": 10, "nome": "GP A", "data": "2026-03-01", "tipo": "Normal", "temporada": "2026"}])
    bets = pd.DataFrame([
        {"usuario_id": 1, "prova_id": 10, "piloto_11": "X", "data_envio": "2026-02-28"},
        {"usuario_id": 2, "prova_id": 10, "piloto_11": "Y", "data_envio": "2026-02-28"},
    ])
    results = pd.DataFrame([{"prova_id": 10, "posicoes": "{11: 'X'}"}])
    with patch("db.repo_bets.get_participantes_temporada_df", return_value=users), \
         patch("db.repo_bets.get_apostas_df", return_value=bets), \
         patch("db.repo_races.get_provas_df", return_value=races), \
         patch("db.repo_races.get_resultados_df", return_value=results), \
         patch("services.classification_service.calcular_pontuacao_lote", return_value=[100, 80]), \
         patch("services.classification_service.get_regras_aplicaveis", return_value={"descarte": True, "quantidade_fichas": 15, "fichas_por_piloto": 5, "qtd_minima_pilotos": 5, "pontos_posicoes": [25, 18, 15, 12, 10], "pontos_11_colocado": 50}), \
         patch("services.classification_service.get_final_results", return_value=None):
        result = build_classification("2026")

    assert result["discard_active"] is True
    assert result["entries"][0]["participant"] == "Ana"
    assert result["entries"][0]["total"] == 100
    assert result["entries"][0]["discard"] == 100
    assert result["entries"][0]["valid_total"] == 0
    assert result["entries"][0]["eleventh_hits"] == 1
    assert result["races"][0]["race_name"] == "GP A"
    assert result["races"][0]["maximum_points"] == 332
    assert result["races"][0]["scores"][0]["points"] == 100
    assert result["races"][0]["scores"][0]["race_position"] == 1
    assert result["races"][0]["scores"][0]["maximum_percentage"] == 30.12
    assert all(score["cumulative_points"] == 0 for score in result["races"][0]["scores"])
    race_snapshot = classification_for_race(result, 10)
    assert race_snapshot["entries"][0]["participant"] == "Ana"
    assert render_classification_png(race_snapshot).read(8) == b"\x89PNG\r\n\x1a\n"


def test_race_comparative_orders_by_race_points_descending():
    """O comparativo da etapa e a imagem da prova ordenam por pontos da prova."""
    clear_all_caches("classificacao")
    users = pd.DataFrame([
        {"id": 1, "nome": "Ana", "perfil": "participante"},
        {"id": 2, "nome": "Beto", "perfil": "participante"},
    ])
    races = pd.DataFrame([
        {"id": 10, "nome": "GP A", "data": "2026-03-01", "tipo": "Normal", "temporada": "2026"},
        {"id": 11, "nome": "GP B", "data": "2026-03-15", "tipo": "Normal", "temporada": "2026"},
    ])
    bets = pd.DataFrame([
        {"usuario_id": 1, "prova_id": 10, "piloto_11": "X", "data_envio": "2026-02-28"},
        {"usuario_id": 2, "prova_id": 10, "piloto_11": "Y", "data_envio": "2026-02-28"},
        {"usuario_id": 1, "prova_id": 11, "piloto_11": "X", "data_envio": "2026-03-14"},
        {"usuario_id": 2, "prova_id": 11, "piloto_11": "Y", "data_envio": "2026-03-14"},
    ])
    results = pd.DataFrame([
        {"prova_id": 10, "posicoes": "{11: 'X'}"},
        {"prova_id": 11, "posicoes": "{11: 'X'}"},
    ])
    # Ana lidera o Total Válido após o descarte, embora o acumulado bruto de Beto seja maior.
    points = [100, 80, 50, 80]
    with patch("db.repo_bets.get_participantes_temporada_df", return_value=users), \
         patch("db.repo_bets.get_apostas_df", return_value=bets), \
         patch("db.repo_races.get_provas_df", return_value=races), \
         patch("db.repo_races.get_resultados_df", return_value=results), \
         patch("services.classification_service.calcular_pontuacao_lote", return_value=points), \
         patch("services.classification_service.get_regras_aplicaveis", return_value={"descarte": True, "quantidade_fichas": 15, "fichas_por_piloto": 5, "qtd_minima_pilotos": 5, "pontos_posicoes": [25, 18, 15, 12, 10], "pontos_11_colocado": 50}), \
         patch("services.classification_service.get_final_results", return_value=None):
        result = build_classification("2026")

    race_b = next(race for race in result["races"] if race["race_id"] == 11)
    # Ordem por pontos da prova: Beto (90), Ana (50)
    assert [score["participant"] for score in race_b["scores"]] == ["Beto", "Ana"]
    assert [score["race_position"] for score in race_b["scores"]] == [1, 2]
    # A posição do campeonato usa o acumulado líquido do descarte: Ana tem 100 e Beto 80.
    assert [score["position"] for score in race_b["scores"]] == [2, 1]
    assert [score["cumulative_points"] for score in race_b["scores"]] == [80, 100]
    # Imagem da prova segue a mesma ordenação por pontos da etapa.
    race_snapshot = classification_for_race(result, 11)
    assert [entry["participant"] for entry in race_snapshot["entries"]] == ["Beto", "Ana"]
    assert [entry["cumulative_points"] for entry in race_snapshot["entries"]] == [80, 100]
    assert render_classification_png(race_snapshot).read(8) == b"\x89PNG\r\n\x1a\n"


def test_race_image_snapshot_uses_race_comparative_columns():
    """A imagem da prova preserva as colunas do comparativo da etapa."""
    race_snapshot = {
        "season": "2026",
        "title": "Classificação BF1 · GP Teste",
        "race_type": "Sprint",
        "maximum_points": 664.0,
        "entries": [
            {"race_position": 1, "position": 2, "participant": "Beto", "points": 90.0, "maximum_percentage": 13.55, "cumulative_points": 110.0},
            {"race_position": 2, "position": 1, "participant": "Ana", "points": 50.0, "maximum_percentage": 7.53, "cumulative_points": 150.0},
        ],
    }
    image = render_classification_png(race_snapshot)
    assert image.read(8) == b"\x89PNG\r\n\x1a\n"


def test_race_snapshot_includes_race_type_and_maximum():
    """classification_for_race expõe tipo e máximo da etapa para o rodapé da imagem."""
    snapshot = {
        "season": "2026",
        "races": [
            {
                "race_id": 11,
                "race_name": "GP B",
                "race_type": "Sprint",
                "maximum_points": 664.0,
                "scores": [
                    {"participant": "Beto", "points": 90.0, "maximum_percentage": 13.55, "cumulative_points": 110.0, "race_position": 1, "position": 2},
                    {"participant": "Ana", "points": 50.0, "maximum_percentage": 7.53, "cumulative_points": 150.0, "race_position": 2, "position": 1},
                ],
            }
        ],
    }
    race_snapshot = classification_for_race(snapshot, 11)
    assert race_snapshot["race_type"] == "Sprint"
    assert race_snapshot["maximum_points"] == 664.0
    entry = race_snapshot["entries"][0]
    assert entry["race_position"] == 1
    assert entry["position"] == 2
    assert entry["points"] == 90.0
    assert entry["maximum_percentage"] == 13.55
    assert entry["cumulative_points"] == 110.0
