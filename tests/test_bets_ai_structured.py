from unittest.mock import patch

import pandas as pd

from services.bets_ai import _gerar_aposta_gemini


def _drivers():
    return pd.DataFrame([
        {"nome": "A", "equipe": "E1"},
        {"nome": "B", "equipe": "E2"},
        {"nome": "C", "equipe": "E3"},
        {"nome": "D", "equipe": "E4"},
    ])


def test_gemini_schema_contains_current_betting_rules():
    rules = {"qtd_minima_pilotos": 2, "quantidade_fichas": 3, "fichas_por_piloto": 2, "mesma_equipe": False}
    with patch("services.bets_ai.gerar_conteudo_gemini", return_value='{"pilotos":["A","B"],"fichas":[1,2],"piloto_11":"C"}') as generate:
        result = _gerar_aposta_gemini(_drivers(), rules, "GP", "Normal", [], [], {})

    assert result == (["A", "B"], [1, 2], "C")
    schema = generate.call_args.kwargs["response_schema"]
    assert schema["properties"]["pilotos"]["items"]["enum"] == ["A", "B", "C", "D"]
    assert schema["properties"]["pilotos"]["minItems"] == 2
    assert schema["properties"]["fichas"]["items"]["maximum"] == 2
    assert "somar exatamente 3 fichas" in generate.call_args.kwargs["prompt"]


def test_inviable_rules_skip_external_gemini_call():
    rules = {"qtd_minima_pilotos": 5, "quantidade_fichas": 3, "fichas_por_piloto": 2, "mesma_equipe": False}
    with patch("services.bets_ai.gerar_conteudo_gemini") as generate:
        assert _gerar_aposta_gemini(_drivers(), rules, "GP", "Normal", [], [], {}) is None
    generate.assert_not_called()
