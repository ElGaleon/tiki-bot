"""Dashboard logic without Streamlit: periods, months, DataFrames and the statistics loader."""

from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import (
    MONTHS_IT,
    WEEKDAYS_IT,
    fmt_date,
    fmt_time,
    fmt_time_range,
    month_bounds,
    previous_month,
)
from ultimate_bot.db.models import Season
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.gym import service as gym
from ultimate_bot.features.stats import service as stats
from ultimate_bot.features.stats.service import (
    AttendanceSheet,
    PlayerHistory,
    PlayerStats,
    group_field,
    group_gym,
    pct,
)

TEAM = "Squadra"
YES = "✅"
MAX_PERIOD_DAYS = 366
SORTS = {"presenze": "Presenze", "percentuale": "Percentuale", "nome": "Cognome"}
CUSTOM = "Personalizzato"


# --- months and periods -------------------------------------------------------------------


@dataclass(frozen=True)
class Month:
    first: date
    prev: date
    next: date | None  # None in the current month

    @property
    def end(self) -> date:
        return month_bounds(self.first)[1]


def month_label(first: date) -> str:
    return f"{MONTHS_IT[first.month - 1]} {first.year}"


def parse_month(text: str | None, today: date) -> date:
    """First day of the month in `AAAA-MM`; malformed or future -> current month."""
    current = today.replace(day=1)
    try:
        year, month = (text or "").split("-")
        first = date(int(year), int(month), 1)
    except ValueError:
        return current
    return min(first, current)


def month_nav(first: date, today: date) -> Month:
    following = month_bounds(first)[1] + timedelta(days=1)
    prev = (first - timedelta(days=1)).replace(day=1)
    return Month(first, prev, following if following <= today else None)


def period_error(start: date, end: date) -> str | None:
    if start > end:
        return "Periodo non valido: la data di inizio è dopo la data di fine."
    if (end - start).days >= MAX_PERIOD_DAYS:
        return "Periodo troppo lungo: al massimo un anno."
    return None


def shortcuts(today: date, season: Season | None) -> dict[str, tuple[date, date]]:
    out = {
        "Mese corrente": (month_bounds(today)[0], today),
        "Mese scorso": previous_month(today),
    }
    if season is not None and season.start_date <= today:
        out["Stagione"] = (season.start_date, min(season.end_date, today))
    return out


# --- statistics -------------------------------------------------------------------------


def sort_rows(rows: list[PlayerStats], by: str, field: bool) -> list[PlayerStats]:
    def name(s: PlayerStats) -> tuple[str, str]:
        return s.player.sort_key

    if by == "nome":
        return sorted(rows, key=name)
    if by == "percentuale":
        return sorted(rows, key=lambda s: (-((s.field_pct if field else s.gym_pct) or -1), name(s)))
    return sorted(rows, key=lambda s: (-(s.field_present if field else s.gym_count), name(s)))


def leaderboard_frame(rows: list[PlayerStats], by: str, field: bool) -> pd.DataFrame:
    ordered = sort_rows(rows, by, field)
    if field:
        data = {
            "Giocatore": [s.player.full_name for s in ordered],
            "Presenze": [f"{s.field_present}/{s.field_held}" for s in ordered],
            "%": [pct(s.field_pct) for s in ordered],
        }
    else:
        data = {
            "Giocatore": [s.player.full_name for s in ordered],
            "Check-in": [str(s.gym_count) for s in ordered],
            "Obiettivo": [pct(s.gym_pct) for s in ordered],
        }
    return pd.DataFrame(data, index=pd.RangeIndex(1, len(ordered) + 1, name="#"))


@dataclass(frozen=True)
class StatisticsData:
    rows: list[PlayerStats]
    field_weeks: list[tuple[date, int]]
    gym_weeks: list[tuple[date, int]]


async def statistics_data(
    session: AsyncSession, start: date, end: date, today: date, player_ids: set[int]
) -> StatisticsData:
    """Leaderboard rows and weekly series, restricted to `player_ids` (empty = everyone)."""
    rows = await stats.compute(session, start, end, today)
    field = await stats.field_presence_dates(session, start, end, today, player_ids or None)
    if player_ids:
        rows = [r for r in rows if r.player.id in player_ids]
    keep = {r.player.id for r in rows}  # staff never in rows, so never in the gym series
    gym_dates = {
        pid: days
        for pid, days in (await gym.checkin_dates(session, start, end)).items()
        if pid in keep
    }
    all_gym = [d for days in gym_dates.values() for d in days]
    return StatisticsData(
        rows, stats.weekly_totals(field, start, end), stats.weekly_totals(all_gym, start, end)
    )


def field_team_line(rows: list[PlayerStats]) -> str:
    present, due, share = group_field(rows)
    return f"Squadra: {present}/{due} · presenza {pct(share)}"


def gym_team_line(rows: list[PlayerStats]) -> str:
    total, target = group_gym(rows)
    return f"Squadra: {total} check-in · obiettivo {pct(target)}"


def weekly_frame(series: list[tuple[date, int]], label: str) -> pd.DataFrame:
    """One row per week, labelled by its Monday (dd/mm), in calendar order."""
    return pd.DataFrame(
        {"Settimana": [f"{monday:%d/%m}" for monday, _ in series], label: [v for _, v in series]}
    )


# --- monthly registers ------------------------------------------------------------------


def day_label(d: date) -> str:
    return f"{WEEKDAYS_IT[d.weekday()]} {d.day}"


def training_label(t: Session) -> str:
    return f"{day_label(t.date)}/{t.date.month} {fmt_time(t.start_time)}"


def _names(sheet: AttendanceSheet) -> list[str]:
    return [p.full_name for p in sheet.players]


def field_frame(sheet: AttendanceSheet) -> pd.DataFrame:
    """Players x held trainings (✅ or empty), then Totale and %, then the team row."""
    columns: dict[str, list[str]] = {}
    per_training = Counter(sid for _, sid in sheet.present)
    for t in sheet.trainings:
        label = training_label(t)
        while label in columns:  # two trainings at the same day and hour
            label += " "
        columns[label] = [YES if (p.id, t.id) in sheet.present else "" for p in sheet.players]
        columns[label].append(str(per_training[t.id]))
    present, due, share = group_field(sheet.stats.values())
    columns["Totale"] = [
        f"{sheet.stats[p.id].field_present}/{sheet.stats[p.id].field_held}" for p in sheet.players
    ] + [f"{present}/{due}"]
    columns["%"] = [pct(sheet.stats[p.id].field_pct) for p in sheet.players] + [pct(share)]
    return pd.DataFrame(columns, index=pd.Index([*_names(sheet), TEAM], name="Giocatore"))


def field_summary(sheet: AttendanceSheet) -> str:
    present, _, share = group_field(sheet.stats.values())
    n = len(sheet.trainings)
    average = present / n if n else 0.0
    return (
        f"{n} allenamenti · media {average:.1f} presenti per allenamento · "
        f"presenza di gruppo {pct(share)}"
    )


def gym_cell(days: list[date], slot: int) -> str:
    """Pale 1 = first check-in of the week, Pale 2 = second; later ones are '+n' extras."""
    if len(days) <= slot:
        return ""
    text = day_label(days[slot])
    if slot == 1 and len(days) > 2:
        text += f" +{len(days) - 2}"
    return text


def gym_frame(sheet: AttendanceSheet) -> pd.DataFrame:
    """Per ISO week Pale 1 / Pale 2, then Check-in and Obiettivo, then the team row."""
    columns: dict[str, list[str]] = {}
    for w in sheet.weeks:
        weeks = [sheet.gym.get(p.id, {}).get(w, []) for p in sheet.players]
        for slot in (0, 1):
            columns[f"{w:%d/%m} Pale {slot + 1}"] = [gym_cell(days, slot) for days in weeks] + [
                str(sum(1 for days in weeks if len(days) > slot))
            ]
    total, target = group_gym(sheet.stats.values())
    columns["Check-in"] = [str(sheet.stats[p.id].gym_count) for p in sheet.players] + [str(total)]
    columns["Obiettivo"] = [pct(sheet.stats[p.id].gym_pct) for p in sheet.players] + [pct(target)]
    return pd.DataFrame(columns, index=pd.Index([*_names(sheet), TEAM], name="Giocatore"))


def gym_summary(sheet: AttendanceSheet) -> str:
    total, target = group_gym(sheet.stats.values())
    average = total / len(sheet.players) if sheet.players else 0.0
    return (
        f"{total} check-in nel mese · media {average:.1f} per giocatore · obiettivo di gruppo "
        f"{pct(target)} (settimane concluse). Riga {TEAM}: giocatori con almeno 1 e 2 check-in."
    )


# --- player history ---------------------------------------------------------------------


def history_frame(history: PlayerHistory) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Data": [fmt_date(t.date) for t, _ in history.trainings],
            "Orario": [fmt_time_range(t.start_time, t.end_time) for t, _ in history.trainings],
            "Luogo": [t.location_name for t, _ in history.trainings],
            "Presenza": ["✅ Presente" if p else "❌ Assente" for _, p in history.trainings],
        }
    )
