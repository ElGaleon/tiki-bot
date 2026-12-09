"""Dashboard logic without Streamlit: periods and the attendance events behind every page.

Every page works on one long table of events, one row per player and counted event:
held trainings ("Allenamento") and two gym slots per ISO week ("Palestra", target 2).
"""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.core.timeutil import fmt_date, iso_weeks, week_monday
from ultimate_bot.db.models import LINE_DEFENSE, LINE_OFFENSE, Match, Player
from ultimate_bot.db.models import TrainingSession as Session
from ultimate_bot.features.gym import service as gym
from ultimate_bot.features.matches import service as matches
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.stats import service as stats

FIELD, GYM = "Allenamento", "Palestra"
KINDS = [FIELD, GYM]
# (label, event kind or None for all): the three shares every page shows.
SHARES: list[tuple[str, str | None]] = [("Totale", None), ("Campo", FIELD), ("Palestra", GYM)]
SHARE_NAMES = [name for name, _ in SHARES]
OUTCOMES = ["Presenza", "Assenza"]
GYM_SLOTS = 2  # the weekly gym target: one "Pal" column per check-in due

LAST_WEEKS, DATE_RANGE, SEASON = "Ultime N settimane", "Range date", "Tutta la stagione"
PERIODS = [LAST_WEEKS, DATE_RANGE, SEASON]
DEFAULT_WEEKS = 4

COLUMNS = [
    "player_id", "rango", "Giocatore", "Data", "Settimana", "Tipo", "Evento", "ordine", "Presente"
]  # fmt: skip


# --- periods ------------------------------------------------------------------------------


def last_weeks(today: date, weeks: int) -> tuple[date, date]:
    return today - timedelta(weeks=weeks), today


def period_error(start: date, end: date) -> str | None:
    if start > end:
        return "Periodo non valido: la data di inizio è dopo la data di fine."
    if (end - start).days >= schedule.MAX_PERIOD_DAYS:
        return "Periodo troppo lungo: al massimo un anno."
    return None


# --- events -------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Event:
    day: date  # training day, or the week's Monday for a gym slot
    kind: str
    label: str
    training_id: int | None = None
    slot: int = 0


def event_rows(
    players: Iterable[Player],
    trainings: Iterable[Session],
    answers: Mapping[tuple[int, int], bool],
    gym_days: Mapping[int, Iterable[date]],
    weeks: Iterable[date],
    today: date,
) -> pd.DataFrame:
    """One row per player and counted event, in calendar order (trainings, then the gym slots).

    Every held training counts for every player, as in `/stats`: no answer means absent.
    A gym slot is present when the week has that many check-ins; a
    missed slot counts once the week is over, for every player, as `/stats` does.
    """
    players = list(players)  # in display order (surname): `rango` keeps it
    events = [_Event(t.date, FIELD, f"{t.date:%d/%m}", training_id=t.id) for t in trainings]
    events += [_Event(w, GYM, "Pal", slot=s) for w in weeks for s in range(GYM_SLOTS)]
    events.sort(key=lambda e: (week_monday(e.day), e.kind == GYM, e.day, e.slot))
    per_week = {p.id: Counter(week_monday(d) for d in gym_days.get(p.id, [])) for p in players}

    rows: list[tuple[object, ...]] = []
    for order, e in enumerate(events):
        for rank, p in enumerate(players):
            if e.training_id is not None:
                present = answers.get((p.id, e.training_id), False)
                counted = True
            else:
                present = per_week[p.id][e.day] > e.slot
                counted = present or e.day + timedelta(days=6) < today
            if counted:
                row = (
                    p.id,
                    rank,
                    p.full_name,
                    e.day,
                    week_monday(e.day),
                    e.kind,
                    e.label,
                    order,
                    present,
                )
                rows.append(row)
    return pd.DataFrame(rows, columns=COLUMNS)


async def load_events(session: AsyncSession, start: date, end: date, today: date) -> pd.DataFrame:
    """Held trainings of [start, end] and gym slots of its ISO weeks (Thursday inside)."""
    trainings = await stats.held_sessions(session, start, end, today)
    answers = await stats.field_answers(session, [t.id for t in trainings])
    weeks = iso_weeks(start, end)
    gym_days = (
        await gym.checkin_dates(session, weeks[0], weeks[-1] + timedelta(days=6)) if weeks else {}
    )
    players = await roster.athletes(session)
    return event_rows(players, trainings, answers, gym_days, weeks, today)


def select(
    frame: pd.DataFrame, player_ids: Collection[int], kinds: Collection[str]
) -> pd.DataFrame:
    return frame[frame["player_id"].isin(player_ids) & frame["Tipo"].isin(kinds)]


def of_kind(frame: pd.DataFrame, kind: str | None) -> pd.DataFrame:
    return frame if kind is None else frame[frame["Tipo"] == kind]


# --- summaries ----------------------------------------------------------------------------


def share(frame: pd.DataFrame) -> float | None:
    """Presences over events, in percent; None without events."""
    return round(float(frame["Presente"].mean()) * 100, 1) if len(frame) else None


def _counts(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    grouped = frame.groupby(by, sort=False)["Presente"]
    out = pd.DataFrame({"Presenze": grouped.sum(), "Eventi": grouped.count()}).reset_index()
    out["Assenze"] = out["Eventi"] - out["Presenze"]
    out["%"] = (out["Presenze"] / out["Eventi"] * 100).round(1)
    return out


def summary_table(frame: pd.DataFrame, kind: str | None = None, suffix: str = "") -> pd.DataFrame:
    """Per player: presences, absences, events and share of one kind (None = all), best first."""
    out = _counts(of_kind(frame, kind), ["player_id", "rango", "Giocatore"])
    out = out.sort_values(["%", "rango"], ascending=[False, True], ignore_index=True)
    return out[["Giocatore", "Presenze", "Assenze", "Eventi", "%"]].rename(
        columns={"Presenze": f"Presenze{suffix}", "Assenze": f"Assenze{suffix}", "%": "% Totale"}
    )


def kind_table(frame: pd.DataFrame) -> pd.DataFrame:
    """One player's presences, absences, events and share per kind."""
    return _counts(frame, ["Tipo"])[["Tipo", "Presenze", "Assenze", "Eventi", "%"]]


def week_label(monday: date) -> str:
    return f"{monday:%d/%m} – {monday + timedelta(days=6):%d/%m}"


def season_weeks(frame: pd.DataFrame) -> list[date]:
    return sorted(set(frame["Settimana"]))


@dataclass(frozen=True)
class Column:
    key: int  # the event's `ordine`
    label: str
    week_start: bool  # first event of a new week


def year_columns(frame: pd.DataFrame) -> list[Column]:
    events = (
        frame[["ordine", "Evento", "Settimana"]].drop_duplicates("ordine").sort_values("ordine")
    )
    out: list[Column] = []
    previous: object = None
    for order, label, monday in events.itertuples(index=False):
        out.append(Column(int(order), str(label), bool(out) and monday != previous))
        previous = monday
    return out


def year_matrix(weeks_frame: pd.DataFrame, totals_frame: pd.DataFrame) -> pd.DataFrame:
    """Players x events of the chosen weeks (True/False, NaN = not counted), then the
    Totale, Campo and Palestra shares of the whole period."""
    if weeks_frame.empty:
        return pd.DataFrame()
    matrix = weeks_frame.pivot_table(
        index=["player_id", "rango", "Giocatore"],
        columns="ordine",
        values="Presente",
        aggfunc="first",
    )
    for name, kind in SHARES:
        part = of_kind(totals_frame, kind).groupby("player_id")["Presente"].mean() * 100
        matrix[name] = part.round(1).reindex(matrix.index.get_level_values("player_id")).to_numpy()
    return matrix.reset_index().sort_values("rango", ignore_index=True)


def pie_frame(player: pd.DataFrame, team: pd.DataFrame) -> pd.DataFrame:
    """Presences and absences of the player and of the team, for the pie charts."""
    rows = []
    for group, part in (("Giocatore", player), ("Squadra", team)):
        present = int(part["Presente"].sum())
        rows += [(group, OUTCOMES[0], present), (group, OUTCOMES[1], len(part) - present)]
    return pd.DataFrame(rows, columns=["Gruppo", "Esito", "Valore"])


def player_events(frame: pd.DataFrame) -> pd.DataFrame:
    """One player's events, newest first."""
    out = frame.sort_values("ordine", ascending=False)
    return pd.DataFrame(
        {
            "Data": [f"{d:%d/%m/%Y}" for d in out["Data"]],
            "Tipo": out["Tipo"].to_list(),
            "Evento": [
                f"Settimana {week_label(w)}" if t == GYM else f"{d:%d/%m}"
                for t, d, w in zip(out["Tipo"], out["Data"], out["Settimana"], strict=True)
            ],
            "Presente": out["Presente"].to_list(),
        }
    )


# --- matches ---------------------------------------------------------------------------------

GAME_COLUMNS = [
    "Giocatore", "Partite", "Punti", *matches.CODES, "+", "-", "+/-", "+/- a partita", "Pull (s)"
]  # fmt: skip


def game_table(stats: list[matches.GameStats], ids: Collection[int]) -> pd.DataFrame:
    """One row per player in `ids`, best +/- first (the order `player_game_stats` gives)."""
    rows = [
        {
            "Giocatore": s.player.full_name,
            "Partite": s.played,
            "Punti": s.points or None,  # empty when lines were not recorded
            **{code: s.counts[code] for code in matches.CODES},
            "+": s.plus,
            "-": s.minus,
            "+/-": s.plus_minus,
            "+/- a partita": round(s.per_match(s.plus_minus), 2),
            "Pull (s)": None if s.mean_hang_time is None else round(s.mean_hang_time, 2),
        }
        for s in stats
        if s.player.id in ids
    ]
    return pd.DataFrame(rows, columns=GAME_COLUMNS)


def match_label(match: Match, score: tuple[int, int]) -> str:
    what = " – ".join(
        x for x in (matches.KIND_LABELS[match.kind], match.tournament, match.opponent) if x
    )
    status = "" if match.finished else " (in corso)"
    return f"{fmt_date(match.date)} · {what} · {score[0]}–{score[1]}{status}"


ON_LINE = "·"  # on the line, no events


def match_grid(points: list[matches.PointDetail], names: Mapping[int, str]) -> pd.DataFrame:
    """Players by points: the codes of each point, "·" when only on the line."""
    players = {pid for p in points for pid in (*p.on_line, *p.events)}
    ordered = sorted(players, key=lambda pid: names.get(pid, "").casefold())
    rows = []
    for pid in ordered:
        row: dict[str, object] = {"Giocatore": names.get(pid, "?")}
        for p in points:
            codes = p.events.get(pid)
            row[str(p.number)] = ",".join(codes) if codes else ON_LINE if pid in p.on_line else ""
        rows.append(row)
    return pd.DataFrame(rows, columns=["Giocatore", *(str(p.number) for p in points)])


def point_table(points: list[matches.PointDetail], names: Mapping[int, str]) -> pd.DataFrame:
    rows = [
        {
            "Punto": p.number,
            "Linea": {LINE_OFFENSE: "Attacco", LINE_DEFENSE: "Difesa"}.get(p.line or "", ""),
            "Segnato": p.scored,
            "Pull": names.get(p.puller_id, "") if p.puller_id else "",
            "Hang-time (s)": p.hang_time,
        }
        for p in points
    ]
    return pd.DataFrame(rows, columns=["Punto", "Linea", "Segnato", "Pull", "Hang-time (s)"])
