"""Consulta efêmera do vencedor mais recente de um circuito F1."""

from __future__ import annotations

import logging
import re
from urllib.parse import quote

import requests

from utils.ttl_cache import ttl_cache
from utils.time_utils import lap_time_to_millis

logger = logging.getLogger(__name__)

JOLPICA_BASE_URL = "https://api.jolpi.ca/ergast/f1"
REQUEST_TIMEOUT = 5


@ttl_cache(ttl=21_600, tags=("telemetry",))
def get_circuit_last_result(circuit_id: str) -> dict[str, str | int | None] | None:
    """Retorna vencedor e melhor volta da corrida mais recente do circuito.

    O resultado é consultado em runtime e mantido somente no cache local; não
    faz parte do catálogo persistido de circuitos.
    """
    circuit_id = str(circuit_id or "").strip()
    if not re.fullmatch(r"[a-z0-9_-]{1,80}", circuit_id):
        return None

    try:
        response = requests.get(
            f"{JOLPICA_BASE_URL}/circuits/{quote(circuit_id, safe='')}/results.json",
            params={"limit": 1000},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        logger.warning("Falha ao consultar último vencedor do circuito %s: %s", circuit_id, exc)
        return None

    try:
        races = payload["MRData"]["RaceTable"].get("Races", [])
    except (KeyError, TypeError):
        return None
    if not isinstance(races, list):
        return None

    def race_order(race: dict) -> tuple[int, int, str]:
        try:
            season = int(race.get("season") or 0)
        except (TypeError, ValueError):
            season = 0
        try:
            round_number = int(race.get("round") or 0)
        except (TypeError, ValueError):
            round_number = 0
        return season, round_number, str(race.get("date") or "")

    latest_race = next(iter(sorted((item for item in races if isinstance(item, dict)), key=race_order, reverse=True)), None)
    if latest_race is None:
        return None
    try:
        latest_season = int(latest_race.get("season"))
    except (TypeError, ValueError):
        latest_season = None
    results = latest_race.get("Results", [])
    if not isinstance(results, list) or not results:
        return None

    winner_result = next((item for item in results if isinstance(item, dict) and str(item.get("position")) == "1"), results[0])
    driver = winner_result.get("Driver", {}) if isinstance(winner_result, dict) else {}
    given_name = str(driver.get("givenName") or "").strip() if isinstance(driver, dict) else ""
    family_name = str(driver.get("familyName") or "").strip() if isinstance(driver, dict) else ""
    winner = " ".join(part for part in (given_name, family_name) if part) or None

    fastest_lap: str | None = None
    fastest_millis: int | None = None
    for result in results:
        fastest = result.get("FastestLap", {}) if isinstance(result, dict) else {}
        if not isinstance(fastest, dict):
            continue
        time_data = fastest.get("Time", {})
        time_value = str(time_data.get("time") or "").strip() if isinstance(time_data, dict) else ""
        if not time_value:
            continue
        try:
            millis = int(time_data.get("millis")) if isinstance(time_data, dict) and time_data.get("millis") is not None else None
        except (TypeError, ValueError):
            millis = None
        millis = millis if millis is not None else lap_time_to_millis(time_value)
        if millis is not None and (fastest_millis is None or millis < fastest_millis):
            fastest_lap = time_value
            fastest_millis = millis

    return {
        "winner": winner,
        "fastest_lap": fastest_lap,
        "fastest_lap_year": latest_season,
    }


def get_circuit_last_winner(circuit_id: str) -> str | None:
    """Compatibilidade para consumidores que precisam somente do vencedor."""
    result = get_circuit_last_result(circuit_id)
    return result.get("winner") if result else None


__all__ = ["get_circuit_last_result", "get_circuit_last_winner"]
