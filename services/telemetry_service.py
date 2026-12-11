"""Snapshot de leitura da Telemetria V4, independente da apresentação."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

from services.painel_controller import ordenar_provas_por_calendario, parse_evento_prova_dt
from utils.datetime_utils import now_sao_paulo
from utils.ttl_cache import ttl_cache


def _records(frame: pd.DataFrame | None) -> list[dict[str, Any]]:
    if not isinstance(frame, pd.DataFrame) or frame.empty:
        return []
    return frame.to_dict("records")


def _number(value: object) -> float:
    parsed = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    return 0.0 if pd.isna(parsed) else float(parsed)


@ttl_cache(ttl=60, tags=("telemetry",))
def build_telemetry_snapshot(
    user_id: int,
    user_name: str,
    season: str,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Monta o resumo apenas com dados persistidos pelo comportamento V3."""
    from db.repo_bets import get_apostas_df, get_participantes_temporada_df, get_posicoes_participantes_df
    from db.repo_races import get_provas_df

    season = str(season)
    now_sp = now or now_sao_paulo()
    races = get_provas_df(season)
    bets = get_apostas_df(season)
    positions = get_posicoes_participantes_df(season)
    participants = get_participantes_temporada_df(season)

    ordered = ordenar_provas_por_calendario(races) if isinstance(races, pd.DataFrame) else pd.DataFrame()
    race_rows = _records(ordered)
    race_order: dict[int, int] = {}
    race_names: dict[int, str] = {}
    next_race: dict[str, Any] | None = None
    for index, row in enumerate(race_rows):
        try:
            race_id = int(row.get("id"))
        except (TypeError, ValueError):
            continue
        race_order[race_id] = index
        race_names[race_id] = str(row.get("nome") or f"Prova {race_id}")
        event_at = parse_evento_prova_dt(row.get("data"), row.get("horario_prova"), now_sp.tzinfo)
        if next_race is None and event_at is not None and event_at >= now_sp:
            next_race = {
                "id": race_id,
                "name": race_names[race_id],
                "round": index + 1,
                "date": event_at.date().isoformat(),
                "time": event_at.strftime("%H:%M"),
                "starts_at": event_at.isoformat(),
                "type": str(row.get("tipo") or "Normal"),
                "circuit_id": str(row.get("circuit_id")) if row.get("circuit_id") else None,
            }

    if next_race is not None:
        from db.circuitos_utils import get_circuit_coordinates, get_circuit_facts
        from services.circuit_winner_service import get_circuit_last_result
        from services.weather_service import get_race_weather
        try:
            coordinates = get_circuit_coordinates(next_race["circuit_id"]) if next_race["circuit_id"] else None
            circuit_facts = get_circuit_facts(next_race["circuit_id"]) if next_race["circuit_id"] else None
            last_result = get_circuit_last_result(next_race["circuit_id"]) if next_race["circuit_id"] else None
        except Exception:
            coordinates = None
            circuit_facts = None
            last_result = None
        if circuit_facts or last_result:
            next_race["circuit_facts"] = {
                **(circuit_facts or {}),
                "last_winner": (last_result or {}).get("winner"),
                "last_fastest_lap": (last_result or {}).get("fastest_lap"),
                "last_fastest_lap_year": (last_result or {}).get("fastest_lap_year"),
            }
        else:
            next_race["circuit_facts"] = None
        if coordinates:
            next_race["weather"] = get_race_weather(coordinates[0], coordinates[1], datetime.fromisoformat(next_race["starts_at"]), now=now_sp)
        else:
            next_race["weather"] = {"available": False, "reason": "Coordenadas do circuito ainda não disponíveis."}

    position_rows = []
    for row in _records(positions):
        try:
            row_user_id = int(row.get("usuario_id"))
            race_id = int(row.get("prova_id"))
        except (TypeError, ValueError):
            continue
        if race_id not in race_order:
            continue
        position_rows.append({
            "user_id": row_user_id,
            "race_id": race_id,
            "position": int(_number(row.get("posicao"))) if _number(row.get("posicao")) else None,
            "points": _number(row.get("pontos")),
            "order": race_order[race_id],
        })

    own_rows = sorted((row for row in position_rows if row["user_id"] == int(user_id)), key=lambda row: row["order"])
    cumulative = 0.0
    evolution = []
    for row in own_rows:
        cumulative += row["points"]
        evolution.append({
            "race_id": row["race_id"],
            "race_name": race_names.get(row["race_id"], f"Prova {row['race_id']}"),
            "position": row["position"],
            "points": row["points"],
            "cumulative_points": round(cumulative, 2),
        })

    names: dict[int, str] = {int(user_id): str(user_name)}
    for row in _records(participants):
        try:
            names[int(row.get("id"))] = str(row.get("nome") or "Participante")
        except (TypeError, ValueError):
            continue

    # spec: telemetria-v4 v1.9 — critério 3
    # O resumo deve usar a mesma posição e o mesmo Total Válido da Classificação,
    # sem manter um segundo cálculo que ignore bônus ou descarte.
    from services.classification_service import build_classification_summary
    classification = build_classification_summary(season)
    ranking = [{
        "position": int(entry["position"]),
        "name": str(entry["participant"]),
        "points": round(_number(entry["valid_total"]), 2),
        "is_current_user": str(entry["participant"]) == str(user_name),
    } for entry in classification.get("entries", [])[:3]]

    own_bet_races: set[int] = set()
    automatic_generation = 0
    for row in _records(bets):
        try:
            if int(row.get("usuario_id")) == int(user_id):
                own_bet_races.add(int(row.get("prova_id")))
                automatic_generation = max(automatic_generation, max(0, int(_number(row.get("automatica")))))
        except (TypeError, ValueError):
            continue

    if next_race is not None:
        next_race["has_bet"] = int(next_race["id"]) in own_bet_races

    current_rules = None
    try:
        from services.rules_service import get_regras_aplicaveis
        next_race_type = str((next_race or {}).get("type") or "Normal")
        rules = get_regras_aplicaveis(season, next_race_type)
        next_penalty_percent = min(100.0, max(0.0, _number(rules.get("penalidade_auto_percent", 20))))
        if next_race is not None:
            current_rules = {
                "name": str(rules.get("nome_regra") or "Regra vigente"),
                "race_type": next_race_type,
                "total_chips": int(_number(rules.get("quantidade_fichas"))),
                "max_chips_per_driver": int(_number(rules.get("fichas_por_piloto"))),
                "minimum_drivers": int(_number(rules.get("qtd_minima_pilotos"))),
                "allow_same_team": bool(rules.get("mesma_equipe")),
                "discard_enabled": bool(rules.get("descarte")),
                "eleventh_bonus": int(_number(rules.get("pontos_11_colocado"))),
                "retirement_penalty_enabled": bool(rules.get("penalidade_abandono")),
                "retirement_penalty_points": int(_number(rules.get("pontos_penalidade"))),
                "automatic_bet_penalty_percent": next_penalty_percent,
                "doubled_sprint_points": bool(rules.get("pontos_dobrada")),
                "position_points": [int(_number(value)) for value in rules.get("pontos_posicoes", [])],
            }
    except Exception:
        next_penalty_percent = 20.0

    return {
        "user_name": str(user_name),
        "season": season,
        "next_race": next_race,
        "current_rules": current_rules,
        "metrics": {
            "current_position": own_rows[-1]["position"] if own_rows else None,
            "points": round(sum(row["points"] for row in own_rows), 2),
            "bets_submitted": len(own_bet_races),
            "races_total": len(race_order),
        },
        "automatic_bet": {
            "benefit_available": automatic_generation == 0,
            "automatic_generation": automatic_generation,
            "next_penalty_percent": next_penalty_percent,
        },
        "evolution": evolution,
        "ranking": ranking,
    }


__all__ = ["build_telemetry_snapshot"]
