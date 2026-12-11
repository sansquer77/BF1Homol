from unittest.mock import patch

from services.circuit_winner_service import get_circuit_last_result


def test_circuit_last_result_uses_most_recent_race_without_persistence():
    get_circuit_last_result.clear()
    payload = {
        "MRData": {"RaceTable": {"Races": [
            {"season": "2024", "round": "5", "Results": [{"position": "1", "Driver": {"givenName": "Old", "familyName": "Winner"}, "FastestLap": {"Time": {"time": "1:30.000", "millis": "90000"}}}]},
            {"season": "2025", "round": "10", "Results": [{"position": "1", "Driver": {"givenName": "New", "familyName": "Winner"}, "FastestLap": {"Time": {"time": "1:22.996", "millis": "82996"}}}]},
        ]}}
    }
    with patch("services.circuit_winner_service.requests.get") as request:
        request.return_value.json.return_value = payload
        request.return_value.raise_for_status.return_value = None
        assert get_circuit_last_result("losail") == {"winner": "New Winner", "fastest_lap": "1:22.996", "fastest_lap_year": 2025}
        request.assert_called_once()
