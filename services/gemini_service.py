"""Cliente centralizado para geração de conteúdo com o SDK oficial Google Gen AI."""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

try:
    from google import genai
    from google.genai import types
except ImportError:  # Permite fallback local enquanto a dependência não está disponível.
    genai = None
    types = None


logger = logging.getLogger(__name__)
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash"
RETRYABLE_STATUS_CODES = frozenset({429, 503})
RETRY_BACKOFF_SECONDS = 0.5


def _status_code(exc: Exception) -> int | None:
    for candidate in (getattr(exc, "status_code", None), getattr(exc, "code", None), getattr(getattr(exc, "response", None), "status_code", None)):
        try:
            return int(candidate)
        except (TypeError, ValueError):
            continue
    match = re.search(r"\b(429|503)\b", str(exc))
    return int(match.group(1)) if match else None


def gemini_disponivel() -> bool:
    """Indica se chave e SDK oficial estão disponíveis."""
    return bool(os.environ.get("GEMINI_API_KEY", "").strip() and genai is not None and types is not None)


def gerar_conteudo_gemini(
    *,
    system_instruction: str,
    prompt: str,
    max_output_tokens: int,
    response_schema: dict[str, Any] | None = None,
    thinking_level: str | None = None,
    timeout_seconds: float = 12.0,
    retry_transient: bool = True,
    operation_name: str = "conteudo",
) -> str | None:
    """Gera conteúdo via Gemini e devolve texto; falhas ficam a cargo do fallback chamador."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or genai is None or types is None:
        return None

    model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    config_kwargs: dict[str, Any] = {
        "system_instruction": system_instruction,
        "max_output_tokens": max_output_tokens,
        "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
    }
    if thinking_level is not None:
        config_kwargs["thinking_config"] = {"thinking_level": thinking_level}
    if response_schema is not None:
        config_kwargs.update(
            response_mime_type="application/json",
            response_json_schema=response_schema,
        )
        # spec: apostas-de-prova v1.10 — saídas estruturadas curtas usam o
        # menor nível de raciocínio compatível com a família do modelo.
        config_kwargs.setdefault("thinking_config", {"thinking_level": "minimal"})

    client = None
    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
        )
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(**config_kwargs),
                )
                text = (response.text or "").strip()
                candidate = (getattr(response, "candidates", None) or [None])[0]
                finish_reason = getattr(candidate, "finish_reason", None)
                if finish_reason and str(finish_reason).upper().split(".")[-1] not in {"STOP", "FINISH_REASON_STOP"}:
                    usage = getattr(response, "usage_metadata", None)
                    logger.warning(
                        "Gemini encerrou a operação %s com finish_reason=%s "
                        "(texto=%s, pensamentos=%s, saída=%s).",
                        operation_name,
                        finish_reason,
                        len(text),
                        getattr(usage, "thoughts_token_count", None),
                        getattr(usage, "candidates_token_count", None),
                    )
                if not text:
                    logger.warning("Gemini retornou resposta vazia (finish_reason=%s).", finish_reason or "indisponível")
                    return None
                return text
            except Exception as exc:
                status_code = _status_code(exc)
                if attempt == 0 and retry_transient and status_code in RETRYABLE_STATUS_CODES:
                    logger.warning(
                        "Gemini respondeu HTTP %s na operação %s; repetindo uma vez após backoff curto.",
                        status_code,
                        operation_name,
                    )
                    time.sleep(RETRY_BACKOFF_SECONDS)
                    continue
                logger.warning("Falha Gemini na operação %s: %s", operation_name, exc)
                return None
    except Exception as exc:
        logger.warning("Falha ao configurar geração de conteúdo via Gemini: %s", exc)
        return None
    finally:
        if client is not None:
            try:
                client.close()
            except Exception as exc:
                logger.debug("Falha ao fechar cliente Gemini: %s", exc)


__all__ = ["DEFAULT_GEMINI_MODEL", "gemini_disponivel", "gerar_conteudo_gemini"]
