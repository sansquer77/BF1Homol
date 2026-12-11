from unittest.mock import patch

from db.circuitos_utils import _extract_circuit_entries_from_season
from db.circuitos_utils import _fetch_circuit_fastest_lap, _refresh_dynamic_fastest_laps


def test_jolpica_circuit_coordinates_are_normalized_for_persistence():
    payload = {"MRData": {"RaceTable": {"Races": [{
        "raceName": "Madrid Grand Prix",
        "Circuit": {"circuitId": "madrid", "circuitName": "Madring", "Location": {
            "locality": "Madrid", "country": "Spain", "lat": "40.467", "long": "-3.617",
        }},
    }]}}}
    circuit = _extract_circuit_entries_from_season(payload)["madrid"]
    assert circuit["latitude"] == 40.467
    assert circuit["longitude"] == -3.617


def test_known_circuit_facts_are_attached_to_catalog_entries():
    payload = {"MRData": {"RaceTable": {"Races": [{
        "raceName": "São Paulo Grand Prix",
        "Circuit": {"circuitId": "interlagos", "circuitName": "Interlagos", "Location": {}},
    }]}}}
    circuit = _extract_circuit_entries_from_season(payload)["interlagos"]
    assert circuit["first_grand_prix"] == 1973
    assert circuit["laps"] == 71
    assert circuit["race_distance_km"] == 305.879


def test_catalog_fastest_lap_parses_jolpica_times_without_millis():
    payload = {"MRData": {"RaceTable": {"Races": [
        {"season": "2024", "Results": [{"FastestLap": {"Time": {"time": "1:22.384"}}}]},
        {"season": "2025", "Results": [{"FastestLap": {"Time": {"time": "1:22.996"}}}]},
    ]}}}
    response = type("Response", (), {"json": lambda self: payload, "raise_for_status": lambda self: None})()
    with patch("db.circuitos_utils.requests.get", return_value=response):
        assert _fetch_circuit_fastest_lap("losail") == "1:22.384"


def test_catalog_does_not_preserve_fastest_lap_when_source_does_not_confirm_it():
    merged = {"losail": {"fastest_lap": "1:24.319"}}
    with patch("db.circuitos_utils._fetch_circuit_fastest_lap", return_value=None):
        _refresh_dynamic_fastest_laps(merged)
    assert merged["losail"]["fastest_lap"] is None
