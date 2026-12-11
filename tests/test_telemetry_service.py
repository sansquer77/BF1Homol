from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pandas as pd

from services.telemetry_service import build_telemetry_snapshot


def test_snapshot_uses_authenticated_user_and_materialized_v3_data():
    races = pd.DataFrame([
        {"id": 10, "nome": "GP Passado", "data": "2026-08-01", "horario_prova": "10:00", "tipo": "Normal", "circuit_id": "interlagos"},
        {"id": 20, "nome": "GP Futuro", "data": "2026-10-01", "horario_prova": "11:00", "tipo": "Sprint", "circuit_id": "baku"},
    ])
    bets = pd.DataFrame([
        {"usuario_id": 7, "prova_id": 10, "automatica": 1},
        {"usuario_id": 7, "prova_id": 20, "automatica": 0},
        {"usuario_id": 8, "prova_id": 10},
    ])
    positions = pd.DataFrame([
        {"usuario_id": 7, "prova_id": 10, "posicao": 2, "pontos": 18},
        {"usuario_id": 8, "prova_id": 10, "posicao": 1, "pontos": 25},
    ])
    users = pd.DataFrame([{"id": 7, "nome": "Ana"}, {"id": 8, "nome": "Beto"}])
    with patch("db.repo_races.get_provas_df", return_value=races), \
         patch("db.repo_bets.get_apostas_df", return_value=bets), \
         patch("db.repo_bets.get_posicoes_participantes_df", return_value=positions), \
         patch("db.repo_bets.get_participantes_temporada_df", return_value=users), \
         patch("db.circuitos_utils.get_circuit_coordinates", return_value=None), \
         patch("db.circuitos_utils.get_circuit_facts", return_value={
             "first_grand_prix": 2016, "laps": 51, "race_distance_km": 306.049,
             "circuit_length_km": 6.003, "fastest_lap": "1:43.009",
         }), \
         patch("services.circuit_winner_service.get_circuit_last_result", return_value={"winner": "Sergio Pérez", "fastest_lap": "1:22.996", "fastest_lap_year": 2025}), \
         patch("services.classification_service.build_classification_summary", return_value={
             "entries": [
                 {"position": 1, "participant": "Beto", "valid_total": 31.0},
                 {"position": 2, "participant": "Ana", "valid_total": 20.0},
             ],
         }), \
         patch("services.rules_service.get_regras_aplicaveis", return_value={
             "nome_regra": "Sprint 2026", "quantidade_fichas": 10, "fichas_por_piloto": 5,
             "qtd_minima_pilotos": 2, "mesma_equipe": False, "descarte": True,
             "pontos_11_colocado": 50, "penalidade_abandono": True, "pontos_penalidade": -5,
             "penalidade_auto_percent": 15, "pontos_dobrada": True,
             "pontos_posicoes": [8, 7, 6, 5, 4, 3, 2, 1],
         }):
        snapshot = build_telemetry_snapshot(
            7, "Ana", "2026", now=datetime(2026, 9, 8, tzinfo=ZoneInfo("America/Sao_Paulo"))
        )

    assert snapshot["user_name"] == "Ana"
    assert snapshot["next_race"]["id"] == 20
    assert snapshot["next_race"]["circuit_id"] == "baku"
    assert snapshot["next_race"]["circuit_facts"]["laps"] == 51
    assert snapshot["next_race"]["circuit_facts"]["last_winner"] == "Sergio Pérez"
    assert snapshot["next_race"]["circuit_facts"]["last_fastest_lap"] == "1:22.996"
    assert snapshot["next_race"]["circuit_facts"]["last_fastest_lap_year"] == 2025
    assert snapshot["next_race"]["has_bet"] is True
    assert snapshot["next_race"]["weather"]["available"] is False
    assert snapshot["metrics"] == {"current_position": 2, "points": 18.0, "bets_submitted": 2, "races_total": 2}
    assert snapshot["automatic_bet"] == {"benefit_available": False, "automatic_generation": 1, "next_penalty_percent": 15.0}
    assert snapshot["current_rules"]["name"] == "Sprint 2026"
    assert snapshot["current_rules"]["race_type"] == "Sprint"
    assert snapshot["current_rules"]["position_points"] == [8, 7, 6, 5, 4, 3, 2, 1]
    assert snapshot["evolution"][0]["cumulative_points"] == 18.0
    assert snapshot["ranking"][0]["name"] == "Beto"
    assert snapshot["ranking"][0]["points"] == 31.0
    assert snapshot["ranking"][1]["is_current_user"] is True
    assert "email" not in snapshot["ranking"][0]


def test_snapshot_returns_valid_empty_contract():
    empty = pd.DataFrame()
    with patch("db.repo_races.get_provas_df", return_value=empty), \
         patch("db.repo_bets.get_apostas_df", return_value=empty), \
         patch("db.repo_bets.get_posicoes_participantes_df", return_value=empty), \
         patch("db.repo_bets.get_participantes_temporada_df", return_value=empty), \
         patch("services.classification_service.build_classification_summary", return_value={"entries": []}), \
         patch("services.rules_service.get_regras_aplicaveis", return_value={"penalidade_auto_percent": 20}):
        snapshot = build_telemetry_snapshot(7, "Ana", "2026")

    assert snapshot["next_race"] is None
    assert snapshot["current_rules"] is None
    assert snapshot["metrics"] == {"current_position": None, "points": 0, "bets_submitted": 0, "races_total": 0}
    assert snapshot["automatic_bet"] == {"benefit_available": True, "automatic_generation": 0, "next_penalty_percent": 20.0}
    assert snapshot["evolution"] == []
    assert snapshot["ranking"] == []
