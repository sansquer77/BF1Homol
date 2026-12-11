"""Leitura canônica da classificação BF1 para a API V4.

A classificação é cacheada por temporada. O cache é invalidado por
`clear_data_cache('classificacao')` após alterações em apostas, resultados,
regras, provas ou participantes.
"""

from __future__ import annotations

import ast
from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

from services.bets_scoring import calcular_pontuacao_lote
from services.championship_service import get_championship_bets_df, get_final_results
from services.rules_service import get_regras_aplicaveis
from utils.dataframe_contracts import APOSTAS_COLUMNS, PROVAS_COLUMNS, RESULTADOS_COLUMNS, USUARIOS_COLUMNS, with_required_columns
from utils.ttl_cache import ttl_cache


def _classification_logo_path() -> Path | None:
    root = Path(__file__).resolve().parents[1]
    for candidate in (root / "BF1 2.0.png", root / "frontend" / "public" / "bf1-icon.png"):
        if candidate.is_file():
            return candidate
    return None


def calculate_totals(total: float, champion: float, vice: float, team: float, discard: float) -> dict[str, float]:
    return {
        "total": float(total),
        "champion_bonus": float(champion),
        "vice_bonus": float(vice),
        "team_bonus": float(team),
        "discard": float(discard),
        "valid_total": float(total) + float(champion) + float(vice) + float(team) - float(discard),
    }


def calculate_movement(previous_position: int | None, current_position: int) -> int | None:
    return None if previous_position is None else int(previous_position) - int(current_position)


def calculate_max_race_points(rules: dict[str, Any], race_type: str = "Normal") -> float:
    """Calcula o teto teórico de uma aposta válida conforme a regra vigente."""
    is_sprint = str(race_type).strip().casefold() == "sprint"
    # spec: classificacao v1.8 — critério 12
    # O teto precisa usar a mesma tabela que o motor de pontuação. A flag
    # `regra_sprint` controla somente a composição especial da aposta.
    raw_points = (
        (rules.get("pontos_sprint_posicoes") or rules.get("pontos_posicoes", []))
        if is_sprint
        else rules.get("pontos_posicoes", [])
    )
    points_table = [max(0.0, float(value or 0)) for value in raw_points]
    total_chips = max(0, int(rules.get("quantidade_fichas", 0) or 0))
    per_driver = max(1, int(rules.get("fichas_por_piloto", total_chips or 1) or 1))
    minimum_drivers = max(1, int(rules.get("qtd_minima_pilotos", rules.get("min_pilotos", 1)) or 1))
    eligible = sorted(points_table, reverse=True)
    if not eligible or total_chips < minimum_drivers or len(eligible) < minimum_drivers:
        return 0.0
    allocations = [1 if index < minimum_drivers else 0 for index in range(len(eligible))]
    remaining = total_chips - minimum_drivers
    for index in range(len(eligible)):
        extra = min(remaining, per_driver - allocations[index])
        allocations[index] += extra
        remaining -= extra
        if remaining == 0:
            break
    if remaining:
        return 0.0
    maximum = sum(chips * points for chips, points in zip(allocations, eligible))
    maximum += max(0.0, float(rules.get("pontos_11_colocado", 0) or 0))
    # spec: classificacao v1.6 — critério 12
    # `pontos_dobrada` pertence à regra Sprint; nunca dobra uma prova Normal.
    if is_sprint and rules.get("pontos_dobrada"):
        maximum *= 2
    return round(maximum, 2)


def _format_points_br(value: float) -> str:
    return f"{float(value):,.2f}".replace(",", "v").replace(".", ",").replace("v", ".")


def _normalize_frames(season: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    from db.repo_bets import get_apostas_df, get_participantes_temporada_df
    from db.repo_races import get_provas_df, get_resultados_df

    users = with_required_columns(get_participantes_temporada_df(season), USUARIOS_COLUMNS)
    races = with_required_columns(get_provas_df(season), PROVAS_COLUMNS)
    bets = with_required_columns(get_apostas_df(season), APOSTAS_COLUMNS)
    results = with_required_columns(get_resultados_df(season), RESULTADOS_COLUMNS)
    for frame, columns in ((users, ["id"]), (races, ["id"]), (bets, ["usuario_id", "prova_id"]), (results, ["prova_id"])):
        for column in columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame.dropna(subset=columns, inplace=True)
        for column in columns:
            frame[column] = frame[column].astype(int)
    return users, races, bets, results


class _ClassificationBase:
    """Container imutável com os dados preparados para classificação."""

    def __init__(self, season: str) -> None:
        users, races, bets, results = _normalize_frames(season)
        self.season = str(season)
        self.users = users
        self.races = races
        self.bets = bets
        self.results = results
        self.participants = users[users["nome"].notna() & (users["nome"].astype(str) != "Master")]

        calculated = bets.copy()
        calculated["__points"] = (
            [0.0 if value is None else float(value) for value in calcular_pontuacao_lote(calculated, results, races, temporada_descarte=season)]
            if not calculated.empty else []
        )
        completed_ids = set(results["prova_id"].tolist())
        completed = calculated[calculated["prova_id"].isin(completed_ids)].copy()
        if "data_envio" in completed.columns:
            completed["__sent"] = pd.to_datetime(completed["data_envio"], errors="coerce")
            completed = completed.sort_values("__sent").drop_duplicates(["usuario_id", "prova_id"], keep="last")
        self.completed = completed
        self.completed_ids = completed_ids

        self.rules = get_regras_aplicaveis(str(season), "Normal")
        self.discard_active = bool(self.rules.get("descarte", False))
        self.final_result = get_final_results(int(season))
        self.championship_map: dict[int, dict[str, Any]] = {}
        if self.final_result:
            championship = get_championship_bets_df(int(season))
            for row in championship.to_dict("records"):
                try:
                    self.championship_map[int(row.get("user_id"))] = row
                except (TypeError, ValueError):
                    continue

        self.eleventh_hits: dict[int, int] = {}
        self.result_eleven: dict[int, str] = {}
        for row in results.to_dict("records"):
            try:
                positions = ast.literal_eval(str(row.get("posicoes") or "{}"))
                self.result_eleven[int(row["prova_id"])] = str(positions.get(11, "")).strip()
            except (ValueError, SyntaxError, TypeError):
                continue
        for row in completed.to_dict("records"):
            if str(row.get("piloto_11") or "").strip() == self.result_eleven.get(int(row["prova_id"]), ""):
                uid = int(row["usuario_id"])
                self.eleventh_hits[uid] = self.eleventh_hits.get(uid, 0) + 1


@ttl_cache(ttl=300, tags=("classificacao",))
def _load_classification_base(season: str) -> _ClassificationBase:
    """Carrega e prepara os dados crus da classificação, compartilhado entre summary e history."""
    return _ClassificationBase(season)


def _build_entries(base: _ClassificationBase) -> list[dict[str, Any]]:
    participant_records = base.participants.to_dict("records")
    completed_race_ids = [int(race_id) for race_id in base.races["id"].tolist() if int(race_id) in base.completed_ids]

    previous_positions: dict[int, int] = {}
    if len(completed_race_ids) > 1:
        previous_ids = set(completed_race_ids[:-1])
        previous_totals: list[tuple[int, float, int]] = []
        for order, row in enumerate(participant_records):
            uid = int(row["id"])
            previous_bets = base.completed[(base.completed["usuario_id"] == uid) & (base.completed["prova_id"].isin(previous_ids))]
            previous_total = float(pd.to_numeric(previous_bets["__points"], errors="coerce").fillna(0).sum()) if not previous_bets.empty else 0.0
            if base.discard_active and not previous_bets.empty:
                previous_total -= float(pd.to_numeric(previous_bets["__points"], errors="coerce").min())
            previous_totals.append((uid, previous_total, order))
        previous_totals.sort(key=lambda item: (-item[1], item[2]))
        previous_positions = {uid: position for position, (uid, _, _) in enumerate(previous_totals, start=1)}

    entries = []
    for row in participant_records:
        uid = int(row["id"])
        own = base.completed[base.completed["usuario_id"] == uid]
        total = float(pd.to_numeric(own["__points"], errors="coerce").fillna(0).sum()) if not own.empty else 0.0
        discard = float(pd.to_numeric(own["__points"], errors="coerce").min()) if base.discard_active and not own.empty else 0.0
        champion_bonus = vice_bonus = team_bonus = 0.0
        championship_hits = 0
        championship_bet = base.championship_map.get(uid)
        if base.final_result and championship_bet:
            if championship_bet.get("champion") == base.final_result.get("champion"):
                champion_bonus = float(base.rules.get("pontos_campeao", 150)); championship_hits += 1
            if championship_bet.get("vice") == base.final_result.get("vice"):
                vice_bonus = float(base.rules.get("pontos_vice", 100)); championship_hits += 1
            if championship_bet.get("team") == base.final_result.get("team"):
                team_bonus = float(base.rules.get("pontos_equipe", 80)); championship_hits += 1
        totals = calculate_totals(total, champion_bonus, vice_bonus, team_bonus, discard)
        entries.append({"user_id": uid, "participant": str(row["nome"]), "eleventh_hits": base.eleventh_hits.get(uid, 0), "championship_hits": championship_hits, **totals})

    entries.sort(key=lambda item: (-item["valid_total"], -item["eleventh_hits"], -item["championship_hits"], item["participant"]))
    previous = None
    for index, entry in enumerate(entries, start=1):
        entry["position"] = index
        entry["difference"] = 0.0 if previous is None else round(previous - entry["valid_total"], 2)
        prior_position = previous_positions.get(int(entry["user_id"]))
        entry["movement"] = calculate_movement(prior_position, index)
        entry.pop("user_id", None)
        previous = entry["valid_total"]
    return entries


def _build_history(base: _ClassificationBase) -> list[dict[str, Any]]:
    participant_records = base.participants.to_dict("records")
    completed_race_ids = [int(race_id) for race_id in base.races["id"].tolist() if int(race_id) in base.completed_ids]
    race_records = base.races.to_dict("records")
    race_names = {int(row["id"]): str(row.get("nome") or "Prova") for row in race_records}
    race_types = {int(row["id"]): str(row.get("tipo") or "Normal") for row in race_records}
    cumulative = {int(row["id"]): 0.0 for row in participant_records}
    lowest_points: dict[int, float | None] = {int(row["id"]): None for row in participant_records}
    names = {int(row["id"]): str(row.get("nome") or "Participante") for row in participant_records}

    race_history: list[dict[str, Any]] = []
    for race_id in completed_race_ids:
        race_type = race_types.get(race_id, "Normal")
        maximum_points = calculate_max_race_points(get_regras_aplicaveis(str(base.season), race_type), race_type)
        points_by_user: dict[int, float] = {}
        for row in participant_records:
            uid = int(row["id"])
            own_race = base.completed[(base.completed["usuario_id"] == uid) & (base.completed["prova_id"] == race_id)]
            points = float(pd.to_numeric(own_race["__points"], errors="coerce").fillna(0).sum()) if not own_race.empty else 0.0
            points_by_user[uid] = points
            cumulative[uid] += points
            if not own_race.empty:
                previous_lowest = lowest_points[uid]
                lowest_points[uid] = points if previous_lowest is None else min(previous_lowest, points)
        valid_cumulative = {
            uid: cumulative[uid] - (lowest_points[uid] or 0.0) if base.discard_active else cumulative[uid]
            for uid in cumulative
        }
        championship_ranking = sorted(valid_cumulative, key=lambda uid: (-valid_cumulative[uid], names[uid]))
        championship_positions = {uid: index for index, uid in enumerate(championship_ranking, start=1)}
        race_ranking = sorted(points_by_user, key=lambda uid: (-points_by_user[uid], names[uid]))
        race_positions = {uid: index for index, uid in enumerate(race_ranking, start=1)}
        # spec: classificacao v1.19 — regra 22
        # A posição da prova segue a pontuação da etapa; a posição do campeonato
        # e o acumulado refletem os pontos de prova após o descarte provisório.
        scores = [{
            "participant": names[uid],
            "points": round(points_by_user[uid], 2),
            "maximum_percentage": round(points_by_user[uid] / maximum_points * 100, 2) if maximum_points else 0.0,
            "cumulative_points": round(valid_cumulative[uid], 2),
            "race_position": race_positions[uid],
            "position": championship_positions[uid],
        } for uid in race_ranking]
        race_history.append({
            "race_id": race_id,
            "race_name": race_names.get(race_id, f"Prova {race_id}"),
            "race_type": race_types.get(race_id, "Normal"),
            "maximum_points": maximum_points,
            "scores": scores,
        })
    return race_history


@ttl_cache(ttl=300, tags=("classificacao",))
def build_classification_summary(season: str) -> dict[str, Any]:
    """Retorna classificação atual (entries) sem o histórico por prova."""
    base = _load_classification_base(season)
    return {"season": base.season, "discard_active": base.discard_active, "entries": _build_entries(base)}


@ttl_cache(ttl=300, tags=("classificacao",))
def build_classification_history(season: str) -> dict[str, Any]:
    """Retorna o histórico de pontuação por prova (races)."""
    base = _load_classification_base(season)
    return {"season": base.season, "races": _build_history(base)}


def build_classification(season: str) -> dict[str, Any]:
    """Retorna classificação completa com entries e histórico (compatibilidade)."""
    summary = build_classification_summary(season)
    history = build_classification_history(season)
    return {**summary, "races": history["races"]}


def classification_for_race(snapshot: dict[str, Any], race_id: int) -> dict[str, Any]:
    race = next((item for item in snapshot.get("races", []) if int(item.get("race_id", -1)) == int(race_id)), None)
    if race is None:
        raise ValueError("Prova sem classificação disponível.")
    # spec: classificacao v1.13 — regras 14 e 15
    # A imagem da prova usa as mesmas colunas do comparativo da etapa e informa
    # o máximo calculado para o tipo da prova no rodapé.
    entries = [{
        "race_position": score["race_position"],
        "position": score["position"],
        "participant": score["participant"],
        "points": score["points"],
        "maximum_percentage": score["maximum_percentage"],
        "cumulative_points": score["cumulative_points"],
        # spec: classificacao v1.11 — regra 13
        # A imagem da prova segue a mesma ordenação decrescente por pontos da etapa.
    } for score in sorted(race["scores"], key=lambda item: (-item["points"], item["participant"]))]
    return {
        "season": snapshot.get("season"),
        "title": f'Classificação BF1 · {race["race_name"]}',
        "race_type": race.get("race_type", "Normal"),
        "maximum_points": race.get("maximum_points", 0.0),
        "entries": entries,
    }


def render_classification_png(snapshot: dict[str, Any]) -> BytesIO:
    """Gera imagem limitada da tabela no servidor."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.patches as mpatches
    import matplotlib.pyplot as plt

    entries = snapshot.get("entries") or []
    # spec: classificacao v1.17 — regras 14, 16 e 21
    # A imagem de prova reproduz as colunas do comparativo da etapa e renderiza
    # `% do máximo` como gráfico de barras preenchido.
    is_race = bool(entries and "race_position" in entries[0])
    if is_race:
        columns = ["Pos. prova", "Pos. campeonato", "Participante", "Pontos na prova", "% do máximo", "Acumulado*"]
        col_widths = (0.09, 0.11, 0.30, 0.16, 0.18, 0.16)
        rows = [
            [
                item["race_position"],
                item["position"],
                item["participant"],
                _format_points_br(item["points"]),
                "",  # preenchido visualmente pela barra
                _format_points_br(item["cumulative_points"]),
            ]
            for item in entries
        ]
    else:
        columns = ["Pos.", "Participante", "Total", "Bônus", "Descarte", "Total válido", "Diferença", "Mov."]
        col_widths = (0.06, 0.29, 0.11, 0.10, 0.10, 0.13, 0.10, 0.11)
        def movement_label(value: int | None) -> str:
            if value is None:
                return "Novo"
            if value > 0:
                return f"↑ {value}"
            if value < 0:
                return f"↓ {abs(value)}"
            return "—"
        rows = [[item["position"], item["participant"], _format_points_br(item["total"]), _format_points_br(item["champion_bonus"] + item["vice_bonus"] + item["team_bonus"]), _format_points_br(item["discard"]), _format_points_br(item["valid_total"]), "—" if item["position"] == 1 else _format_points_br(item["difference"]), movement_label(item.get("movement"))] for item in entries]

    height = min(20.0, max(4.8, len(rows) * 0.42 + 2.4))
    width = 14.0
    dpi = max(96, min(130, int((6_100_000 / (width * height)) ** 0.5)))
    bottom_margin = 0.08 if is_race else 0.055
    figure, axis = plt.subplots(figsize=(width, height), dpi=dpi)
    figure.subplots_adjust(left=0.025, right=0.975, top=0.82, bottom=bottom_margin)
    axis.axis("off")
    title = snapshot.get("title") or f'Classificação BF1 · {snapshot.get("season", "")}'
    figure.text(0.5, 0.91, title, ha="center", va="center", fontsize=20, fontweight="bold")
    logo_path = _classification_logo_path()
    if logo_path:
        logo_axis = figure.add_axes((0.025, 0.835, 0.095, 0.13), anchor="NW", zorder=2)
        logo_axis.imshow(mpimg.imread(logo_path))
        logo_axis.axis("off")
    table = axis.table(
        cellText=rows or [["—", "Sem dados", "0", "0", "0", "0", "—", "Novo"]],
        colLabels=columns,
        colWidths=col_widths,
        bbox=(0, 0, 1, 1),
        cellLoc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(10)
    participant_column = 2 if is_race else 1
    for (row, column), cell in table.get_celld().items():
        cell.set_edgecolor("#333842")
        if row == 0:
            cell.set_facecolor("#E10600")
            cell.set_text_props(color="white", fontweight="bold")
        elif row % 2 == 0:
            cell.set_facecolor("#ECEEF2")
        if row > 0 and column == participant_column:
            cell.set_text_props(ha="left")
            cell.PAD = 0.035

    if is_race:
        percentage_column = columns.index("% do máximo")
        # Garante que as posições das células estejam calculadas.
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        max_percent = max((item["maximum_percentage"] for item in entries), default=0.0)
        for row_index, item in enumerate(entries, start=1):
            cell = table[(row_index, percentage_column)]
            extent = cell.get_window_extent(renderer)
            x0, y0 = figure.transFigure.inverted().transform((extent.x0, extent.y0))
            x1, y1 = figure.transFigure.inverted().transform((extent.x1, extent.y1))
            cell_width = x1 - x0
            cell_height = y1 - y0
            padding_x = cell_width * 0.06
            padding_y = cell_height * 0.18
            bar_max_width = cell_width - padding_x * 2
            bar_height = cell_height - padding_y * 2
            ratio = min(1.0, item["maximum_percentage"] / 100.0) if max_percent else 0.0
            bar_width = bar_max_width * ratio
            # Fundo sutil para a área da barra.
            figure.patches.append(mpatches.FancyBboxPatch(
                (x0 + padding_x, y0 + padding_y),
                bar_max_width, bar_height,
                boxstyle="round,pad=0,rounding_size=0.003",
                facecolor="#ECEEF2",
                edgecolor="none",
                transform=figure.transFigure,
                zorder=3,
            ))
            if bar_width > 0:
                figure.patches.append(mpatches.FancyBboxPatch(
                    (x0 + padding_x, y0 + padding_y),
                    bar_width, bar_height,
                    boxstyle="round,pad=0,rounding_size=0.003",
                    facecolor="#E10600",
                    edgecolor="none",
                    transform=figure.transFigure,
                    zorder=4,
                ))
            figure.text(
                x0 + padding_x + bar_max_width - 0.005,
                y0 + cell_height / 2,
                f"{item['maximum_percentage']:.1f}%",
                ha="right", va="center",
                fontsize=9, fontweight="bold", color="#15181d",
                transform=figure.transFigure,
                zorder=5,
            )
        # spec: classificacao v1.13 — regra 15
        # Rodapé informa o máximo da etapa conforme o tipo de prova.
        race_type = snapshot.get("race_type", "Normal")
        maximum_points = snapshot.get("maximum_points", 0.0)
        figure.text(
            0.975, 0.02,
            f"Máximo da etapa ({race_type}): {_format_points_br(maximum_points)} pontos",
            ha="right", va="center",
            fontsize=10, color="#5A6474",
            transform=figure.transFigure,
        )
        figure.text(
            0.025, 0.02,
            "* O acumulado já considera os descartes aplicáveis até a etapa.",
            ha="left", va="center",
            fontsize=10, color="#5A6474",
            transform=figure.transFigure,
        )

    buffer = BytesIO()
    try:
        figure.savefig(buffer, format="png", bbox_inches="tight", facecolor="white")
        buffer.seek(0)
        return buffer
    except Exception:
        buffer.close()
        raise
    finally:
        plt.close(figure)


__all__ = [
    "build_classification",
    "build_classification_summary",
    "build_classification_history",
    "calculate_max_race_points",
    "calculate_movement",
    "calculate_totals",
    "classification_for_race",
    "render_classification_png",
]
