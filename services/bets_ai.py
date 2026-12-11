"""Recursos de IA/contexto para geração automática de apostas."""

from __future__ import annotations

import ast
import json
import logging
from typing import Optional

import pandas as pd

from utils.data_utils import (
    get_circuit_id_por_nome_prova,
    get_constructor_standings,
    get_driver_standings,
    get_fastest_lap_times,
    get_frequencia_11_por_piloto,
    get_historico_circuito,
    get_posicoes_recentes,
    get_qualifying_grid_ultima_corrida,
    get_qualifying_vs_race_delta,
    get_taxa_dnf_por_piloto,
)
from utils.data_utils import get_current_season
from utils.json_utils import extract_json_object as _extrair_json_texto
from services.gemini_service import gerar_conteudo_gemini

logger = logging.getLogger(__name__)
MAX_GEMINI_CONTEXT_CHARS = 5200


def _get_resumo_ultimas_apostas(usuario_id: int, apostas_df: pd.DataFrame, limite: int = 3) -> list[dict]:
    if apostas_df.empty:
        return []
    ap = apostas_df[apostas_df["usuario_id"] == usuario_id].copy()
    if ap.empty:
        return []
    if "data_envio" in ap.columns:
        ap["__envio"] = pd.to_datetime(ap["data_envio"], errors="coerce")
        ap = ap.sort_values(by=["__envio"])
    ap = ap.drop_duplicates(subset=["prova_id"], keep="last")
    ap = ap.sort_values(by=["prova_id"], ascending=False).head(limite)

    out = []
    for _, row in ap.iterrows():
        try:
            fichas = [int(x) for x in str(row.get("fichas", "")).split(",") if str(x).strip() != ""]
        except Exception:
            fichas = []
        out.append(
            {
                "pilotos": [p.strip() for p in str(row.get("pilotos", "")).split(",") if p.strip()],
                "fichas": fichas,
                "piloto_11": str(row.get("piloto_11", "")).strip(),
            }
        )
    return out


def _get_resumo_cenario_campeonato(resultados_df: pd.DataFrame, provas_df: pd.DataFrame, limite: int = 3) -> list[dict]:
    if resultados_df.empty:
        return []
    res = resultados_df.copy()
    if "prova_id" in res.columns:
        res = res.sort_values(by=["prova_id"], ascending=False).head(limite)

    provas_nome = {}
    if not provas_df.empty and "id" in provas_df.columns and "nome" in provas_df.columns:
        provas_nome = dict(zip(provas_df["id"], provas_df["nome"]))

    out = []
    for _, row in res.iterrows():
        posicoes = {}
        try:
            posicoes = ast.literal_eval(str(row.get("posicoes", "{}")))
            if not isinstance(posicoes, dict):
                posicoes = {}
        except Exception:
            posicoes = {}
        top3 = [str(posicoes.get(i, "")).strip() for i in [1, 2, 3]]
        out.append(
            {
                "prova": str(provas_nome.get(row.get("prova_id"), f"Prova {row.get('prova_id')}")),
                "top3": [p for p in top3 if p],
            }
        )
    return out


def _get_contexto_temporada_atual_ergast(temporada: Optional[str] = None, nome_prova: Optional[str] = None) -> dict:
    contexto = {
        "src": "ergast",
        "s": None,
        "tp": [],
        "tc": [],
        "du": {"top": [], "bot": []},
        "vr": [],
        "qg": {},
        "rp5": {},
        "rp8": {},
        "hc": {},
        "fr11": {},
        "dnf": {},
        "circuit_id": None,
    }

    try:
        temporada_resolvida = str(temporada or get_current_season())
    except Exception:
        temporada_resolvida = "current"

    contexto["s"] = temporada_resolvida

    try:
        df_pilotos = get_driver_standings(temporada_resolvida)
        if not df_pilotos.empty:
            top_pilotos = []
            for _, row in df_pilotos.head(8).iterrows():
                top_pilotos.append(
                    {
                        "p": int(row.get("Position", 0) or 0),
                        "n": str(row.get("Driver", "")).strip(),
                        "e": str(row.get("Constructor", "")).strip(),
                        "pt": int(row.get("Points", 0) or 0),
                    }
                )
            contexto["tp"] = top_pilotos
    except Exception:
        pass

    try:
        df_construtores = get_constructor_standings(temporada_resolvida)
        if not df_construtores.empty:
            top_construtores = []
            for _, row in df_construtores.head(5).iterrows():
                top_construtores.append(
                    {
                        "p": int(row.get("Position", 0) or 0),
                        "n": str(row.get("Constructor", "")).strip(),
                        "pt": int(row.get("Points", 0) or 0),
                    }
                )
            contexto["tc"] = top_construtores
    except Exception:
        pass

    try:
        df_delta = get_qualifying_vs_race_delta(temporada_resolvida)
        if not df_delta.empty:
            top_delta = []
            bottom_delta = []
            for _, row in df_delta.sort_values("Delta", ascending=False).head(5).iterrows():
                top_delta.append(
                    {
                        "n": str(row.get("Driver", "")).strip(),
                        "d": int(row.get("Delta", 0) or 0),
                    }
                )
            for _, row in df_delta.sort_values("Delta", ascending=True).head(4).iterrows():
                bottom_delta.append(
                    {
                        "n": str(row.get("Driver", "")).strip(),
                        "d": int(row.get("Delta", 0) or 0),
                    }
                )
            contexto["du"] = {"top": top_delta, "bot": bottom_delta}
    except Exception:
        pass

    try:
        df_volta_rapida = get_fastest_lap_times(temporada_resolvida)
        if not df_volta_rapida.empty:
            voltas = []
            for _, row in df_volta_rapida.head(5).iterrows():
                voltas.append({"n": str(row.get("Driver", "")).strip(), "t": str(row.get("Fastest Lap", "")).strip()})
            contexto["vr"] = voltas
    except Exception:
        pass

    try:
        contexto["qg"] = get_qualifying_grid_ultima_corrida(temporada_resolvida)
    except Exception:
        pass

    try:
        contexto["rp5"] = get_posicoes_recentes(temporada_resolvida, n_corridas=5)
    except Exception:
        pass

    try:
        contexto["rp8"] = get_posicoes_recentes(temporada_resolvida, n_corridas=8)
    except Exception:
        pass

    try:
        contexto["dnf"] = get_taxa_dnf_por_piloto(temporada_resolvida, n_corridas=8)
    except Exception:
        pass

    try:
        ano = int(temporada_resolvida)
        seasons_11 = [str(ano - 2), str(ano - 1), str(ano)]
    except Exception:
        seasons_11 = None

    try:
        contexto["fr11"] = get_frequencia_11_por_piloto(seasons_11)
    except Exception:
        pass

    try:
        if nome_prova:
            circuit_id = get_circuit_id_por_nome_prova(temporada_resolvida, nome_prova)
            if circuit_id:
                contexto["circuit_id"] = circuit_id
                contexto["hc"] = get_historico_circuito(circuit_id, n_anos=4, season_ref=temporada_resolvida)
    except Exception:
        pass

    return contexto


def _canonical_json(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def _reduce_context_for_limit(data: dict) -> dict:
    d = dict(data)
    erg = dict(d.get("erg", {}))

    # Remove primeiro campos geralmente mais verbosos, preservando fr11
    # (sinal chave para escolha do piloto_11).
    for heavy_key in ("rp8", "hc", "vr"):
        erg.pop(heavy_key, None)

    erg2 = dict(erg)
    if "tp" in erg2:
        erg2["tp"] = erg2.get("tp", [])[:5]
    if "tc" in erg2:
        erg2["tc"] = erg2.get("tc", [])[:3]
    du = dict(erg2.get("du", {}))
    if du:
        du["top"] = du.get("top", [])[:3]
        du["bot"] = du.get("bot", [])[:2]
        erg2["du"] = du

    if "ua" in d:
        d["ua"] = d.get("ua", [])[:2]
    if "cz" in d:
        d["cz"] = d.get("cz", [])[:2]

    d["erg"] = erg2
    return d


def _minimal_context_for_limit(data: dict) -> dict:
    erg = dict(data.get("erg", {}))
    du = dict(erg.get("du", {}))
    return {
        "v": data.get("v", 1),
        "alvo": data.get("alvo", {}),
        "pd": data.get("pd", []),
        "rg": data.get("rg", {}),
        "ua": data.get("ua", [])[:1],
        "cz": data.get("cz", [])[:1],
        "erg": {
            "src": erg.get("src", "ergast"),
            "s": erg.get("s"),
            "tp": erg.get("tp", [])[:3],
            "tc": erg.get("tc", [])[:2],
            "du": {"top": du.get("top", [])[:2], "bot": du.get("bot", [])[:1]},
            "vr": [],
        },
    }


def _build_compact_json_with_meta(payload_data: dict) -> tuple[str, str]:
    compact = _canonical_json(payload_data)
    if len(compact) <= MAX_GEMINI_CONTEXT_CHARS:
        return compact, "none"

    reduced = _reduce_context_for_limit(payload_data)
    compact_reduced = _canonical_json(reduced)
    if len(compact_reduced) <= MAX_GEMINI_CONTEXT_CHARS:
        return compact_reduced, "reduced"

    minimal = _minimal_context_for_limit(payload_data)
    return _canonical_json(minimal), "minimal"


def _build_compact_prompt_payload(
    nome_prova: str,
    tipo_prova: str,
    pilotos_disponiveis: list[str],
    min_pilotos: int,
    qtd_fichas: int,
    fichas_max: int,
    permite_mesma_equipe: bool,
    ultimas_apostas: list[dict],
    cenario: list[dict],
    contexto_ergast: dict,
) -> tuple[str, str]:
    payload_data = {
        "v": 1,
        "alvo": {"nome": nome_prova, "tipo": tipo_prova},
        "pd": pilotos_disponiveis,
        "rg": {"min": min_pilotos, "qf": qtd_fichas, "fmax": fichas_max, "me": permite_mesma_equipe},
        "ua": ultimas_apostas,
        "cz": cenario,
        "erg": contexto_ergast,
    }
    return _build_compact_json_with_meta(payload_data)


def _validar_formato_json_resposta(
    parsed: dict,
    pilotos_disponiveis: list[str] | None = None,
    qtd_fichas: int | None = None,
    fichas_max: int | None = None,
    min_pilotos: int = 1,
) -> bool:
    if not isinstance(parsed, dict):
        return False
    expected = {"pilotos", "fichas", "piloto_11"}
    if set(parsed.keys()) != expected:
        return False
    pilotos = parsed.get("pilotos", [])
    fichas = parsed.get("fichas", [])
    piloto_11 = str(parsed.get("piloto_11", "")).strip()

    if not isinstance(pilotos, list) or not isinstance(fichas, list):
        return False
    if len(pilotos) == 0 or len(pilotos) != len(fichas):
        return False
    if len(pilotos) < int(min_pilotos):
        return False
    if not piloto_11:
        return False

    try:
        pilotos_norm = [str(p).strip() for p in pilotos]
        fichas_int = [int(x) for x in fichas]
    except Exception:
        return False

    if any(f <= 0 for f in fichas_int):
        return False
    if qtd_fichas is not None and sum(fichas_int) != int(qtd_fichas):
        return False
    if fichas_max is not None and any(f > int(fichas_max) for f in fichas_int):
        return False

    if len(set(p.lower() for p in pilotos_norm)) != len(pilotos_norm):
        return False
    if piloto_11.lower() in {p.lower() for p in pilotos_norm}:
        return False

    if pilotos_disponiveis:
        pd_norm = {str(p).strip().lower() for p in pilotos_disponiveis}
        if any(p.lower() not in pd_norm for p in pilotos_norm):
            return False
        if piloto_11.lower() not in pd_norm:
            return False

    return True


def _gerar_aposta_gemini(
    pilotos_df: pd.DataFrame,
    regras: dict,
    nome_prova: str,
    tipo_prova: str,
    ultimas_apostas: list[dict],
    cenario: list[dict],
    contexto_ergast: dict,
) -> Optional[tuple[list[str], list[int], str]]:
    pilotos_disponiveis = [str(x) for x in pilotos_df["nome"].tolist()] if not pilotos_df.empty else []
    min_pilotos = int(regras.get("qtd_minima_pilotos") or regras.get("min_pilotos", 3))
    qtd_fichas = int(regras.get("quantidade_fichas", 15))
    fichas_max = int(regras.get("fichas_por_piloto", qtd_fichas))
    permite_mesma_equipe = bool(regras.get("mesma_equipe", False))
    max_pilotos = min(len(pilotos_disponiveis), qtd_fichas)
    if max_pilotos < min_pilotos or fichas_max < 1 or qtd_fichas < min_pilotos:
        logger.warning("Regras inviáveis para geração Gemini; usando fallback local sem consumir chamada externa.")
        return None
    if not permite_mesma_equipe and "equipe" in pilotos_df.columns:
        equipes_disponiveis = {str(eq).strip() for eq in pilotos_df["equipe"].tolist() if str(eq).strip()}
        if len(equipes_disponiveis) < min_pilotos:
            logger.warning("Equipes insuficientes para as regras vigentes; usando fallback local sem chamar Gemini.")
            return None

    contexto_compacto_json, context_fallback_mode = _build_compact_prompt_payload(
        nome_prova=nome_prova,
        tipo_prova=tipo_prova,
        pilotos_disponiveis=pilotos_disponiveis,
        min_pilotos=min_pilotos,
        qtd_fichas=qtd_fichas,
        fichas_max=fichas_max,
        permite_mesma_equipe=permite_mesma_equipe,
        ultimas_apostas=ultimas_apostas,
        cenario=cenario,
        contexto_ergast=contexto_ergast,
    )
    logger.debug(
        "Gemini payload context size=%d fallback=%s limit=%d",
        len(contexto_compacto_json),
        context_fallback_mode,
        MAX_GEMINI_CONTEXT_CHARS,
    )

    system_prompt = (
        "Você é um assistente de estratégia de bolão de F1. "
        "Responda apenas JSON válido, sem markdown. "
        "Não invente pilotos fora da lista pd. "
        "Se houver incerteza, faça uma aposta conservadora e viável. "
        "Use criatividade controlada: varie escolhas e distribuição entre chamadas quando houver alternativas plausíveis, "
        "mas evite sugestões irreais. "
        "Priorize pilotos de melhor desempenho recente/classificação e só assuma risco moderado. "
        "Evite concentrar muitas fichas em pilotos de baixo desempenho. "
        "Legenda: alvo={nome,tipo}, pd=pilotos_disponiveis, "
        "rg={min=min_pilotos,qf=total_fichas,fmax=max_fichas_por_piloto,me=permite_mesma_equipe}, "
        "ua=ultimas_apostas_do_usuario, cz=top3_resultados_recentes, "
        "erg.tp=classificacao_pilotos[{p=posicao,n=nome,e=equipe,pt=pontos}], "
        "erg.tc=classificacao_construtores, erg.du=delta_quali_corrida[top=ganhou,bot=perdeu], "
        "erg.qg=grid_quali_ultima_corrida[nome:posicao], "
        "erg.rp5/rp8=posicoes_ultimas_corridas[nome:[pos1,pos2,...]], "
        "erg.hc=media_posicao_neste_circuito[nome:media], "
        "erg.fr11=frequencia_P11[nome:0.0_a_1.0], "
        "erg.dnf=taxa_abandono[nome:0.0_a_1.0]. "
        "Priorize rp5, hc e tp. Use fr11 para piloto_11. Evite dnf alto."
    )
    user_prompt = (
        "Dados de entrada (JSON canônico compacto):\n"
        f"{contexto_compacto_json}\n"
        f"A aposta DEVE usar entre {min_pilotos} e {max_pilotos} pilotos, "
        f"somar exatamente {qtd_fichas} fichas, usar de 1 a {fichas_max} fichas por piloto, "
        "não repetir pilotos e manter piloto_11 fora da lista pilotos. "
        + ("Pilotos da mesma equipe são permitidos. " if permite_mesma_equipe else "Não escolha dois pilotos da mesma equipe. ") +
        "Gere uma aposta viável com este formato JSON EXATO: "
        "{\"pilotos\": [\"Nome\"], \"fichas\": [1,2], \"piloto_11\": \"Nome\"}."
    )

    try:
        content = gerar_conteudo_gemini(
            system_instruction=system_prompt,
            prompt=user_prompt,
            max_output_tokens=260,
            response_schema={
                "type": "object",
                "properties": {
                    "pilotos": {
                        "type": "array", "minItems": min_pilotos, "maxItems": max_pilotos,
                        "items": {"type": "string", "enum": pilotos_disponiveis},
                        "description": "Pilotos únicos escolhidos para receber fichas.",
                    },
                    "fichas": {
                        "type": "array", "minItems": min_pilotos, "maxItems": max_pilotos,
                        "items": {"type": "integer", "minimum": 1, "maximum": fichas_max},
                        "description": f"Valores alinhados a pilotos e cuja soma deve ser exatamente {qtd_fichas}.",
                    },
                    "piloto_11": {"type": "string", "enum": pilotos_disponiveis, "description": "Piloto que não pode constar em pilotos."},
                },
                "required": ["pilotos", "fichas", "piloto_11"],
                "additionalProperties": False,
            },
            operation_name="geracao_aposta",
        )
        parsed = _extrair_json_texto(content)
        if not parsed:
            logger.warning("Gemini não produziu JSON utilizável para a aposta; usando fallback local.")
            return None
        if not _validar_formato_json_resposta(
            parsed,
            pilotos_disponiveis=pilotos_disponiveis,
            qtd_fichas=qtd_fichas,
            fichas_max=fichas_max,
            min_pilotos=min_pilotos,
        ):
            logger.warning("Gemini produziu aposta incompatível com as regras vigentes; usando fallback local.")
            return None
        pilotos = [str(p).strip() for p in parsed.get("pilotos", []) if str(p).strip()]
        fichas = [int(x) for x in parsed.get("fichas", [])]
        piloto_11 = str(parsed.get("piloto_11", "")).strip()
        if not pilotos or not fichas or not piloto_11:
            return None
        return pilotos, fichas, piloto_11
    except Exception as e:
        logger.warning("Falha na geração via Gemini para aposta estratégica: %s", e)
        return None


__all__ = [
    "_extrair_json_texto",
    "_get_resumo_ultimas_apostas",
    "_get_resumo_cenario_campeonato",
    "_get_contexto_temporada_atual_ergast",
    "_gerar_aposta_gemini",
]
