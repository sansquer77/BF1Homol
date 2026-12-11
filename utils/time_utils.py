"""Conversões puras para tempos de volta da Fórmula 1."""

from __future__ import annotations

import re


def lap_time_to_millis(value: object) -> int | None:
    """Converte ``M:SS.mmm`` (ou ``SS.mmm``) para milissegundos."""
    match = re.fullmatch(r"(?:(\d+):)?(\d{1,2})\.(\d{1,3})", str(value or "").strip())
    if not match:
        return None
    minutes = int(match.group(1) or 0)
    seconds = int(match.group(2))
    if seconds >= 60:
        return None
    milliseconds = int(match.group(3).ljust(3, "0"))
    return (minutes * 60 + seconds) * 1000 + milliseconds
