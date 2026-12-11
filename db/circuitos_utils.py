"""Utilitarios para base de circuitos F1 (Ergast/Jolpica)."""

from __future__ import annotations

import json
import logging
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from typing import Iterable
from urllib.parse import quote

import requests

from db.db_schema import db_connect, get_table_columns
from utils.cache_utils import clear_data_cache
from utils.time_utils import lap_time_to_millis

logger = logging.getLogger(__name__)

BASE_URL = "https://api.jolpi.ca/ergast/f1"
REQUEST_TIMEOUT = 12
TRACK_SOURCE_URL = "https://raw.githubusercontent.com/julesr0y/f1-circuits-svg/main"
TRACK_SVG_MAX_BYTES = 256_000
SUBSTITUTE_CIRCUIT_SEASONS = {"sepang": "2017", "portimao": "2021", "imola": "2021"}
# IDs returned by Jolpica do not always use the upstream SVG catalog's IDs.
# Keep the app's canonical IDs stable and translate only at the source boundary.
TRACK_CIRCUIT_ID_ALIASES = {
    "albert_park": "melbourne",
    "villeneuve": "montreal",
    "red_bull_ring": "spielberg",
    "spa": "spa-francorchamps",
    "americas": "austin",
    "rodriguez": "mexico-city",
    "vegas": "las-vegas",
    "losail": "lusail",
}

# Catálogo canônico de fatos estáveis usados pelo quadro da Telemetria. A
# atualização do calendário copia estes valores para PostgreSQL, permitindo
# que uma nova edição seja propagada pela mesma ação "Atualizar circuitos".
CIRCUIT_FACTS = {
    "albert_park": (1996, 58, 306.124, 5.278),
    "shanghai": (2004, 56, 305.066, 5.451),
    "suzuka": (1987, 53, 307.471, 5.807),
    "bahrain": (2004, 57, 308.238, 5.412),
    "jeddah": (2021, 50, 308.450, 6.174),
    "miami": (2022, 57, 308.326, 5.412),
    "villeneuve": (1978, 70, 305.270, 4.361),
    "monaco": (1950, 78, 260.286, 3.337),
    "catalunya": (1991, 66, 307.236, 4.657),
    "imola": (1980, 63, 309.049, 4.909),
    "portimao": (2020, 66, 306.826, 4.684),
    "red_bull_ring": (1970, 71, 306.452, 4.318),
    "silverstone": (1950, 52, 306.198, 5.891),
    "spa": (1950, 44, 308.052, 7.004),
    "hungaroring": (1986, 70, 306.630, 4.381),
    "zandvoort": (1950, 72, 306.587, 4.259),
    "monza": (1950, 53, 306.720, 5.793),
    "baku": (2016, 51, 306.049, 6.003),
    "marina_bay": (2008, 62, 306.143, 4.940),
    "americas": (2012, 56, 308.405, 5.513),
    "rodriguez": (1963, 71, 305.354, 4.304),
    "interlagos": (1973, 71, 305.879, 4.309),
    "vegas": (2023, 50, 309.958, 6.201),
    "losail": (2021, 57, 308.664, 5.419),
    "yas_marina": (2009, 58, 306.183, 5.281),
}


def ensure_circuitos_f1_table() -> None:
    """Cria a tabela base de circuitos quando ausente."""
    with db_connect() as conn:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS circuitos_f1 (
                circuit_id TEXT PRIMARY KEY,
                circuit_name TEXT NOT NULL,
                country TEXT,
                locality TEXT,
                aliases TEXT,
                track_svg TEXT,
                first_grand_prix INTEGER,
                laps INTEGER,
                race_distance_km DOUBLE PRECISION,
                circuit_length_km DOUBLE PRECISION,
                fastest_lap TEXT,
                atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_circuitos_f1_country ON circuitos_f1(country)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_circuitos_f1_locality ON circuitos_f1(locality)")
        columns = get_table_columns(conn, "circuitos_f1")
        if "latitude" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN latitude DOUBLE PRECISION")
        if "longitude" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN longitude DOUBLE PRECISION")
        if "track_svg" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN track_svg TEXT")
        if "first_grand_prix" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN first_grand_prix INTEGER")
        if "laps" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN laps INTEGER")
        if "race_distance_km" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN race_distance_km DOUBLE PRECISION")
        if "circuit_length_km" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN circuit_length_km DOUBLE PRECISION")
        if "fastest_lap" not in columns:
            c.execute("ALTER TABLE circuitos_f1 ADD COLUMN fastest_lap TEXT")
        conn.commit()


def ensure_provas_circuit_id_column() -> None:
    """Garante coluna circuit_id em provas, sem quebrar bancos legados."""
    with db_connect() as conn:
        c = conn.cursor()
        cols = get_table_columns(conn, 'provas')
        if "circuit_id" not in cols:
            c.execute("ALTER TABLE provas ADD COLUMN circuit_id TEXT REFERENCES circuitos_f1(circuit_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_provas_circuit_id ON provas(circuit_id)")
        conn.commit()


def _extract_circuit_entries_from_season(data: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    try:
        races = data["MRData"]["RaceTable"].get("Races", [])
    except (KeyError, TypeError):
        races = []

    for race in races:
        circuit = race.get("Circuit", {})
        location = circuit.get("Location", {})
        circuit_id = str(circuit.get("circuitId", "")).strip()
        if not circuit_id:
            continue

        race_name = str(race.get("raceName", "")).strip()
        circuit_name = str(circuit.get("circuitName", "")).strip() or race_name or circuit_id
        locality = str(location.get("locality", "")).strip() or None
        country = str(location.get("country", "")).strip() or None
        try:
            latitude = float(location.get("lat"))
            longitude = float(location.get("long"))
        except (TypeError, ValueError):
            latitude = longitude = None

        aliases = {
            race_name,
            circuit_name,
            locality or "",
            country or "",
        }
        aliases_clean = sorted({a for a in aliases if a})
        fact_values = CIRCUIT_FACTS.get(circuit_id, (None, None, None, None))
        facts = {
            "first_grand_prix": fact_values[0],
            "laps": fact_values[1],
            "race_distance_km": fact_values[2],
            "circuit_length_km": fact_values[3],
            # A volta mais rápida só entra após consulta histórica bem-sucedida.
            "fastest_lap": None,
        }

        existing = out.get(circuit_id)
        if existing is None:
            out[circuit_id] = {
                "circuit_name": circuit_name,
                "country": country,
                "locality": locality,
                "latitude": latitude,
                "longitude": longitude,
                "aliases": aliases_clean,
                **facts,
            }
        else:
            # Mantem circuito e agrega aliases entre chamadas/temporadas.
            existing_aliases = set(existing.get("aliases", []))
            existing_aliases.update(aliases_clean)
            existing["aliases"] = sorted(existing_aliases)
            if not existing.get("circuit_name") and circuit_name:
                existing["circuit_name"] = circuit_name
            if not existing.get("country") and country:
                existing["country"] = country
            if not existing.get("locality") and locality:
                existing["locality"] = locality
            if existing.get("latitude") is None and latitude is not None:
                existing["latitude"] = latitude
            if existing.get("longitude") is None and longitude is not None:
                existing["longitude"] = longitude
            for key, value in facts.items():
                if value is not None:
                    existing[key] = value

    return out


def _fetch_season_json(season: str) -> dict | None:
    url = f"{BASE_URL}/{season}.json"
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.warning("Falha ao consultar Ergast/Jolpica para temporada %s: %s", season, e)
        return None


def _fetch_circuit_fastest_lap(circuit_id: str) -> str | None:
    """Consulta a menor volta de corrida conhecida para atualizar o catálogo."""
    if not re.fullmatch(r"[a-z0-9_-]{1,80}", circuit_id):
        return None
    try:
        response = requests.get(
            f"{BASE_URL}/circuits/{quote(circuit_id, safe='')}/results.json",
            params={"limit": 1000},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
        races = payload["MRData"]["RaceTable"].get("Races", [])
    except (KeyError, TypeError, ValueError, requests.exceptions.RequestException) as exc:
        logger.warning("Falha ao consultar volta mais rápida do circuito %s: %s", circuit_id, exc)
        return None
    except Exception as exc:
        logger.warning("Falha inesperada ao consultar volta mais rápida do circuito %s: %s", circuit_id, exc)
        return None

    best_millis: int | None = None
    best_time: str | None = None
    for race in races if isinstance(races, list) else []:
        for result in race.get("Results", []) if isinstance(race, dict) else []:
            fastest = result.get("FastestLap", {}) if isinstance(result, dict) else {}
            time_data = fastest.get("Time", {}) if isinstance(fastest, dict) else {}
            time_value = str(time_data.get("time") or "").strip() if isinstance(time_data, dict) else ""
            if not time_value:
                continue
            try:
                millis = int(time_data.get("millis")) if isinstance(time_data, dict) and time_data.get("millis") is not None else None
            except (TypeError, ValueError):
                millis = None
            # A Jolpica response may omit ``millis`` even when ``time`` is valid.
            millis = millis if millis is not None else lap_time_to_millis(time_value)
            # spec: telemetria-v4 v1.18 — critério 27
            if millis is not None and (best_millis is None or millis < best_millis):
                best_millis, best_time = millis, time_value
    return best_time


def _refresh_dynamic_fastest_laps(merged: dict[str, dict]) -> None:
    """Substitui o fallback estático quando a fonte histórica responde."""
    circuit_ids = sorted(merged)
    with ThreadPoolExecutor(max_workers=8) as executor:
        values = executor.map(_fetch_circuit_fastest_lap, circuit_ids)
        for circuit_id, fastest_lap in zip(circuit_ids, values):
            # Não preserva fallback potencialmente defasado quando a fonte não
            # confirma o valor durante a atualização do catálogo.
            merged[circuit_id]["fastest_lap"] = fastest_lap


def _fetch_track_catalog() -> list[dict] | None:
    try:
        response = requests.get(f"{TRACK_SOURCE_URL}/circuits.json", timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        catalog = response.json()
        if not isinstance(catalog, list):
            return None
        return catalog
    except Exception as exc:
        logger.warning("Falha ao consultar o catálogo de desenhos de circuitos: %s", exc)
        return None


def _fetch_track_svg(circuit_id: str, catalog: list[dict]) -> str | None:
    if not re.fullmatch(r"[a-z0-9_-]{1,80}", circuit_id):
        return None
    catalog_id = TRACK_CIRCUIT_ID_ALIASES.get(circuit_id, circuit_id)
    canonical = catalog_id.replace("_", "-").casefold()
    circuit = next((item for item in catalog if isinstance(item, dict) and str(item.get("id") or "").replace("_", "-").casefold() == canonical), None)
    layouts = circuit.get("layouts", []) if circuit else []
    if not isinstance(layouts, list) or not layouts:
        return None
    layout_id = str(layouts[-1].get("layoutId") or "") if isinstance(layouts[-1], dict) else ""
    if not re.fullmatch(r"[a-z0-9-]{1,100}", layout_id):
        return None
    url = f"{TRACK_SOURCE_URL}/circuits/minimal/white/{quote(layout_id, safe='')}.svg"
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        content = response.content
        # spec: calendario v1.10 — critérios 18 e 21
        _validate_track_svg(content)
        return content.decode("utf-8")
    except Exception as exc:
        logger.warning("Falha ao obter desenho do circuito %s: %s", circuit_id, exc)
        return None


def _validate_track_svg(content: bytes) -> None:
    if not content or len(content) > TRACK_SVG_MAX_BYTES or b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
        raise ValueError("SVG vazio, grande demais ou com declaração XML proibida")
    root = ET.fromstring(content)
    if root.tag.split("}")[-1].lower() != "svg":
        raise ValueError("O arquivo retornado não tem raiz SVG")
    for element in root.iter():
        if element.tag.split("}")[-1].lower() in {"script", "foreignobject", "iframe", "object", "embed"}:
            raise ValueError("O SVG contém conteúdo ativo não permitido")
        for key, value in element.attrib.items():
            attr = key.split("}")[-1].lower()
            if attr.startswith("on") or (attr in {"href", "src"} and not value.startswith("#")):
                raise ValueError("O SVG contém atributo ou referência externa não permitida")


def _merge_substitute_circuit_entries(merged: dict[str, dict]) -> int:
    """Inclui Sepang, Portimão e Imola para manter as pistas substitutas disponíveis."""
    missing = set(SUBSTITUTE_CIRCUIT_SEASONS) - set(merged)
    processed = 0
    for season in sorted({SUBSTITUTE_CIRCUIT_SEASONS[circuit_id] for circuit_id in missing}):
        data = _fetch_season_json(season)
        if not data:
            continue
        processed += 1
        entries = _extract_circuit_entries_from_season(data)
        for circuit_id in missing:
            if SUBSTITUTE_CIRCUIT_SEASONS[circuit_id] == season and circuit_id in entries:
                merged[circuit_id] = entries[circuit_id]
    return processed


def _persist_missing_track_svgs() -> int:
    catalog = _fetch_track_catalog()
    if catalog is None:
        return 0
    with db_connect() as conn:
        cur = conn.cursor()
        cur.execute("SELECT circuit_id FROM circuitos_f1 WHERE track_svg IS NULL ORDER BY circuit_id")
        missing_ids = [str(row["circuit_id"]) for row in (cur.fetchall() or []) if row.get("circuit_id")]
    with ThreadPoolExecutor(max_workers=8) as executor:
        downloaded = [
            (circuit_id, svg)
            for circuit_id, svg in zip(missing_ids, executor.map(lambda value: _fetch_track_svg(value, catalog), missing_ids))
            if svg is not None
        ]
    updated = 0
    if downloaded:
        with db_connect() as conn:
            cur = conn.cursor()
            for circuit_id, svg in downloaded:
                # Preserve any concurrent successful write for the same circuit.
                cur.execute(
                    "UPDATE circuitos_f1 SET track_svg = %s WHERE circuit_id = %s AND track_svg IS NULL",
                    (svg, circuit_id),
                )
                updated += max(0, cur.rowcount or 0)
            conn.commit()
    return updated


def get_circuit_track_svg(circuit_id: str) -> str | None:
    """Retorna o SVG persistido para um ID canônico de circuito."""
    ensure_circuitos_f1_table()
    with db_connect() as conn:
        cur = conn.cursor()
        cur.execute("SELECT track_svg FROM circuitos_f1 WHERE circuit_id = %s", (circuit_id,))
        row = cur.fetchone()
        value = str(row["track_svg"]) if row and row.get("track_svg") else None
        if value:
            try:
                _validate_track_svg(value.encode("utf-8"))
            except (ET.ParseError, ValueError):
                logger.warning("SVG persistido inválido para o circuito %s", circuit_id)
                return None
        return value


def atualizar_base_circuitos(seasons: Iterable[str]) -> dict[str, int]:
    """Atualiza tabela circuitos_f1 a partir das temporadas informadas.

    Retorna contagem de temporadas processadas e circuitos upsertados.
    """
    ensure_circuitos_f1_table()

    seasons_norm = sorted({str(s).strip() for s in seasons if str(s).strip()})
    if not seasons_norm:
        return {"temporadas": 0, "circuitos": 0, "fatos": 0}

    merged: dict[str, dict] = {}
    processed = 0

    for season in seasons_norm:
        data = _fetch_season_json(season)
        if not data:
            continue
        processed += 1
        entries = _extract_circuit_entries_from_season(data)
        for circuit_id, item in entries.items():
            if circuit_id not in merged:
                merged[circuit_id] = item
            else:
                old = merged[circuit_id]
                aliases = set(old.get("aliases", []))
                aliases.update(item.get("aliases", []))
                old["aliases"] = sorted(aliases)
                if not old.get("circuit_name") and item.get("circuit_name"):
                    old["circuit_name"] = item["circuit_name"]
                if not old.get("country") and item.get("country"):
                    old["country"] = item["country"]
                if not old.get("locality") and item.get("locality"):
                    old["locality"] = item["locality"]
                if old.get("latitude") is None and item.get("latitude") is not None:
                    old["latitude"] = item["latitude"]
                if old.get("longitude") is None and item.get("longitude") is not None:
                    old["longitude"] = item["longitude"]
                for key in ("first_grand_prix", "laps", "race_distance_km", "circuit_length_km", "fastest_lap"):
                    if item.get(key) is not None:
                        old[key] = item[key]

    processed += _merge_substitute_circuit_entries(merged)
    if not merged:
        return {"temporadas": processed, "circuitos": 0, "fatos": 0}

    _refresh_dynamic_fastest_laps(merged)

    with db_connect() as conn:
        c = conn.cursor()
        for circuit_id, item in merged.items():
            c.execute(
                """
                INSERT INTO circuitos_f1 (circuit_id, circuit_name, country, locality, latitude, longitude, aliases, first_grand_prix, laps, race_distance_km, circuit_length_km, fastest_lap, atualizado_em)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                ON CONFLICT(circuit_id) DO UPDATE SET
                    circuit_name = excluded.circuit_name,
                    country = excluded.country,
                    locality = excluded.locality,
                    latitude = excluded.latitude,
                    longitude = excluded.longitude,
                    aliases = excluded.aliases,
                    first_grand_prix = COALESCE(excluded.first_grand_prix, circuitos_f1.first_grand_prix),
                    laps = COALESCE(excluded.laps, circuitos_f1.laps),
                    race_distance_km = COALESCE(excluded.race_distance_km, circuitos_f1.race_distance_km),
                    circuit_length_km = COALESCE(excluded.circuit_length_km, circuitos_f1.circuit_length_km),
                    fastest_lap = excluded.fastest_lap,
                    atualizado_em = CURRENT_TIMESTAMP
                """,
                (
                    circuit_id,
                    str(item.get("circuit_name") or circuit_id),
                    item.get("country"),
                    item.get("locality"),
                    item.get("latitude"),
                    item.get("longitude"),
                    json.dumps(item.get("aliases", []), ensure_ascii=False),
                    item.get("first_grand_prix"),
                    item.get("laps"),
                    item.get("race_distance_km"),
                    item.get("circuit_length_km"),
                    item.get("fastest_lap"),
                ),
            )
        conn.commit()

    stored_track_svgs = _persist_missing_track_svgs()
    clear_data_cache("circuit_assets", "calendar", "telemetry")
    facts_count = sum(1 for item in merged.values() if any(item.get(key) is not None for key in ("first_grand_prix", "laps", "race_distance_km", "circuit_length_km", "fastest_lap")))
    logger.info("✓ Base de circuitos atualizada: %s temporadas, %s circuitos, %s fatos, %s SVG(s)", processed, len(merged), facts_count, stored_track_svgs)
    return {"temporadas": processed, "circuitos": len(merged), "fatos": facts_count}


def get_circuitos_df():
    """Retorna DataFrame de circuitos para uso em UI."""
    import pandas as pd

    ensure_circuitos_f1_table()
    with db_connect() as conn:
        c = conn.cursor()
        c.execute(
            """
            SELECT circuit_id, circuit_name, country, locality, latitude, longitude, aliases, first_grand_prix, laps, race_distance_km, circuit_length_km, fastest_lap, atualizado_em
            FROM circuitos_f1
            ORDER BY circuit_name ASC
            """
        )
        rows = c.fetchall()
        records = [dict(r) for r in rows]
        return pd.DataFrame(records)


def get_circuit_coordinates(circuit_id: str) -> tuple[float, float] | None:
    """Retorna coordenadas persistidas sem consultar serviços externos."""
    ensure_circuitos_f1_table()
    with db_connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT latitude, longitude FROM circuitos_f1 WHERE circuit_id = %s",
            (str(circuit_id),),
        )
        row = cur.fetchone()
        cur.close()
    if not row or row.get("latitude") is None or row.get("longitude") is None:
        return None
    return float(row["latitude"]), float(row["longitude"])


def get_circuit_facts(circuit_id: str) -> dict[str, int | float | str | None] | None:
    """Retorna fatos do circuito persistidos pelo catálogo administrativo."""
    ensure_circuitos_f1_table()
    with db_connect() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT first_grand_prix, laps, race_distance_km, circuit_length_km, fastest_lap FROM circuitos_f1 WHERE circuit_id = %s",
            (str(circuit_id),),
        )
        row = cur.fetchone()
    if not row or not any(row.get(key) is not None for key in ("first_grand_prix", "laps", "race_distance_km", "circuit_length_km", "fastest_lap")):
        return None
    return {
        "first_grand_prix": int(row["first_grand_prix"]) if row.get("first_grand_prix") is not None else None,
        "laps": int(row["laps"]) if row.get("laps") is not None else None,
        "race_distance_km": float(row["race_distance_km"]) if row.get("race_distance_km") is not None else None,
        "circuit_length_km": float(row["circuit_length_km"]) if row.get("circuit_length_km") is not None else None,
        "fastest_lap": str(row["fastest_lap"]) if row.get("fastest_lap") is not None else None,
    }


def get_temporadas_existentes_provas() -> list[str]:
    """Lista temporadas existentes na tabela provas (fallback para ano atual)."""
    from datetime import datetime

    with db_connect() as conn:
        c = conn.cursor()
        cols = get_table_columns(conn, 'provas')
        if "temporada" not in cols:
            return [str(datetime.now().year)]

        c.execute("SELECT DISTINCT temporada FROM provas WHERE temporada IS NOT NULL AND TRIM(temporada) <> '' ORDER BY temporada")
        rows = [str(r['temporada']).strip() for r in c.fetchall() if r and r['temporada']]
        return rows or [str(datetime.now().year)]
