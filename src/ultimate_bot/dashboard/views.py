"""Streamlit pages. Data comes from the async services; tables from `data.py`."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date

import altair as alt
import streamlit as st
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import DatabaseSettings
from ultimate_bot.core.timeutil import fmt_date, month_bounds, today
from ultimate_bot.dashboard import data
from ultimate_bot.db.base import create_engine, create_sessionmaker
from ultimate_bot.db.models import Player, Season
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.stats import service as stats

OUT_OF_SEASON = "Periodo fuori stagione: nessuna presenza da contare."
SERIES_COLOR = "#2a78d6"  # slot 1 of the validated reference palette


def query[T](fn: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Run one read on a short-lived engine: Streamlit scripts are synchronous."""

    async def go() -> T:
        engine = create_engine(DatabaseSettings().database_url)
        try:
            async with create_sessionmaker(engine)() as session:
                return await fn(session)
        finally:
            await engine.dispose()

    return asyncio.run(go())


# --- month registers --------------------------------------------------------------------


def _month() -> data.Month:
    """The month shared by both registers; `?mese=AAAA-MM` sets it on first load."""
    now = today()
    if "month" not in st.session_state:
        st.session_state["month"] = data.parse_month(st.query_params.get("mese"), now)
    m = data.month_nav(st.session_state["month"], now)

    def go(first: date) -> None:
        st.session_state["month"] = first

    left, mid, right = st.columns([1, 2, 1])
    left.button(f"← {data.month_label(m.prev)}", on_click=go, args=(m.prev,), width="stretch")
    mid.subheader(data.month_label(m.first))
    right.button(
        f"{data.month_label(m.next)} →" if m.next else "—",
        on_click=go,
        args=(m.next,),
        disabled=m.next is None,
        width="stretch",
    )
    return m


def _sheet(m: data.Month) -> stats.AttendanceSheet | None:
    """The month's sheet, limited to the season; None (and a note) when outside it."""
    period = schedule.counting_period(query(schedule.get_season), m.first, m.end)
    if period is None:
        st.info(OUT_OF_SEASON)
        return None
    start, end = period
    if (start, end) != (m.first, m.end):
        st.caption(f"Stagione: {fmt_date(start)} – {fmt_date(end)}")
    return query(lambda s: stats.attendance_sheet(s, start, end, today()))


def field_page() -> None:
    st.title("🥏 Presenze campo")
    m = _month()
    sheet = _sheet(m)
    if sheet is None:
        return
    if not sheet.players or not sheet.trainings:
        st.info("Nessun allenamento nel mese.")
        return
    st.dataframe(data.field_frame(sheet), width="stretch")
    st.caption(data.field_summary(sheet))


def gym_page() -> None:
    st.title("🏋️ Presenze palestra")
    m = _month()
    sheet = _sheet(m)
    if sheet is None:
        return
    if not sheet.players:
        st.info("Nessun giocatore registrato.")
        return
    st.dataframe(data.gym_frame(sheet), width="stretch")
    st.caption(data.gym_summary(sheet))


# --- statistics ---------------------------------------------------------------------------


def _period(season: Season | None, key: str) -> tuple[date, date] | None:
    """Chosen period limited to the season, where attendance counts."""
    season_shortcuts = data.shortcuts(today(), season)
    options = [*season_shortcuts, data.CUSTOM]
    choice = st.segmented_control("Periodo", options, default=options[0], key=f"{key}_period")
    if choice in season_shortcuts:
        start, end = season_shortcuts[choice]
    else:
        first = month_bounds(today())[0]
        picked = st.date_input(
            "Dal – al", value=(first, today()), format="DD/MM/YYYY", key=f"{key}_dates"
        )
        if not isinstance(picked, tuple) or len(picked) != 2:
            st.info("Scegli la data di inizio e quella di fine.")
            return None
        start, end = picked
    if error := data.period_error(start, end):
        st.error(error)
        return None
    counted = schedule.counting_period(season, start, end)
    if counted is None:
        st.info(OUT_OF_SEASON)
        return None
    start, end = counted
    st.caption(f"{fmt_date(start)} – {fmt_date(end)}")
    return start, end


def _week_chart(series: list[tuple[date, int]], label: str, title: str) -> None:
    """Weekly columns, one series, one baseline; tooltip per week."""
    frame = data.weekly_frame(series, label)
    chart = (
        alt.Chart(frame, title=title)
        .mark_bar(size=18, color=SERIES_COLOR, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X(
                "Settimana:N",
                sort=frame["Settimana"].tolist(),  # calendar order, not alphabetical
                title=None,
                axis=alt.Axis(labelAngle=0),
            ),
            y=alt.Y(f"{label}:Q", title=None, axis=alt.Axis(tickMinStep=1)),
            tooltip=[alt.Tooltip("Settimana:N", title="Settimana dal"), f"{label}:Q"],
        )
        .properties(height=240)
    )
    st.altair_chart(chart, width="stretch")


def _charts(field: list[tuple[date, int]], gym_weeks: list[tuple[date, int]]) -> None:
    st.subheader("Andamento")
    left, right = st.columns(2)
    with left:
        _week_chart(field, "Presenze", "Presenze al campo per settimana")
    with right:
        _week_chart(gym_weeks, "Check-in", "Check-in palestra per settimana")


def statistics_page() -> None:
    st.title("📊 Statistiche")
    now = today()
    everyone = query(roster.athletes)
    season = query(schedule.get_season)
    period = _period(season, "stats")
    chosen: list[Player] = st.multiselect(
        "Giocatori",
        everyone,
        format_func=lambda p: p.full_name,
        placeholder="Tutti i giocatori",
    )
    sort = st.selectbox(
        "Ordina per", list(data.SORTS), format_func=lambda k: data.SORTS[k], key="stats_sort"
    )
    if period is None:
        return
    start, end = period
    ids = {p.id for p in chosen}
    result = query(lambda s: data.statistics_data(s, start, end, now, ids))
    rows = result.rows
    if not rows:
        st.info("Nessun giocatore nel periodo.")
        return
    left, right = st.columns(2)
    with left:
        st.subheader("🥏 Campo")
        st.dataframe(data.leaderboard_frame(rows, sort, field=True), width="stretch")
        st.caption(data.field_team_line(rows))
    with right:
        st.subheader("🏋️ Palestra")
        st.dataframe(data.leaderboard_frame(rows, sort, field=False), width="stretch")
        st.caption(data.gym_team_line(rows))
    _charts(result.field_weeks, result.gym_weeks)


# --- player -----------------------------------------------------------------------------


def player_page() -> None:
    st.title("👤 Giocatore")
    everyone = query(roster.athletes)
    if not everyone:
        st.info("Nessun giocatore registrato.")
        return
    player = st.selectbox("Giocatore", everyone, format_func=lambda p: p.full_name)
    season = query(schedule.get_season)
    period = _period(season, "player")
    if player is None or period is None:
        return
    start, end = period

    async def load(s: AsyncSession) -> tuple[stats.PlayerHistory, list[date]]:
        history = await stats.player_history(s, player, start, end, today())
        return history, await stats.field_presence_dates(s, start, end, today(), [player.id])

    history, field = query(load)
    present = sum(1 for _, p in history.trainings if p)
    a, b = st.columns(2)
    a.metric("Campo", f"{present}/{len(history.trainings)}")
    b.metric("Palestra", f"{len(history.gym_dates)} check-in")
    _charts(
        stats.weekly_totals(field, start, end),
        stats.weekly_totals(history.gym_dates, start, end),
    )
    st.subheader("🥏 Allenamenti")
    if history.trainings:
        st.dataframe(data.history_frame(history), hide_index=True, width="stretch")
    else:
        st.info("Nessun allenamento nel periodo.")
    st.subheader("🏋️ Palestra")
    st.write(", ".join(fmt_date(d) for d in history.gym_dates) or "Nessun check-in nel periodo.")


# (title, page function, url path). The first one is what /sito opens.
PAGES: list[tuple[str, Callable[[], None], str]] = [
    ("Presenze campo", field_page, "campo"),
    ("Presenze palestra", gym_page, "palestra"),
    ("Statistiche", statistics_page, "statistiche"),
    ("Giocatore", player_page, "giocatore"),
]
