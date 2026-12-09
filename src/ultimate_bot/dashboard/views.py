"""Streamlit page: sidebar filters and the Statistiche, Anno, Giocatore and Partite views.

Data comes from the async services; every table is built by `data.py`.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date
from html import escape

import altair as alt
import pandas as pd
import streamlit as st
from pandas.io.formats.style import Styler
from sqlalchemy.ext.asyncio import AsyncSession

from ultimate_bot.config import DatabaseSettings
from ultimate_bot.core.timeutil import fmt_date, today
from ultimate_bot.dashboard import data
from ultimate_bot.db.base import create_engine, create_sessionmaker
from ultimate_bot.db.models import Match, Season
from ultimate_bot.features.matches import service as matches
from ultimate_bot.features.roster import service as roster
from ultimate_bot.features.schedule import service as schedule

STATS, YEAR, PLAYER, MATCHES = "Statistiche", "Anno", "Giocatore", "Partite"
PAGES = [STATS, YEAR, PLAYER, MATCHES]  # the first one is what /sito opens
OUT_OF_SEASON = "Periodo fuori stagione: nessuna presenza da contare."
PRESENT_COLOR, ABSENT_COLOR = "#2a78d6", "#a3a3a3"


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


def events(start: date, end: date) -> pd.DataFrame:
    return query(lambda s: data.load_events(s, start, end, today()))


# --- percentages ----------------------------------------------------------------------------


def percent_style(value: object) -> str:
    if not isinstance(value, int | float) or pd.isna(value):
        return ""
    if value >= 78:
        return "color: #16a34a; font-weight: 700"
    if value >= 63:
        return "color: #ca8a04; font-weight: 700"
    return "color: #dc2626; font-weight: 700"


def percent(value: object) -> str:
    return "" if not isinstance(value, int | float) or pd.isna(value) else f"{value:.1f}%"


def styled(table: pd.DataFrame, column: str) -> Styler:
    return table.style.format({column: percent}).map(percent_style, subset=[column])


def metrics(frame: pd.DataFrame) -> None:
    cols = st.columns(3)
    for col, label, kind in (
        (cols[0], "Presenze totali", None),
        (cols[1], "Presenze campo allenamento", data.FIELD),
        (cols[2], "Presenze palestra", data.GYM),
    ):
        col.metric(label, percent(data.share(data.of_kind(frame, kind))) or "–")


# --- sidebar --------------------------------------------------------------------------------


def chosen_period(season: Season | None, season_only: bool = True) -> tuple[date, date] | None:
    """Sidebar period, limited to the season unless `season_only` is False (match stats
    predate the bot); None (and a note) if empty."""
    now = today()
    with st.sidebar:
        mode = st.radio("Periodo", data.PERIODS)
        if mode == data.LAST_WEEKS:
            weeks = st.number_input("Settimane", 1, 52, data.DEFAULT_WEEKS)
            start, end = data.last_weeks(now, int(weeks))
        elif mode == data.DATE_RANGE:
            default = data.last_weeks(now, data.DEFAULT_WEEKS)
            picked = st.date_input("Range date", value=default, format="DD/MM/YYYY")
            if not isinstance(picked, tuple) or len(picked) != 2:
                st.info("Scegli la data di inizio e quella di fine.")
                return None
            start, end = picked
        else:
            start, end = schedule.season_period(season, now)
    if error := data.period_error(start, end):
        st.error(error)
        return None
    if not season_only:
        return start, end
    counted = schedule.counting_period(season, start, end)
    if counted is None:
        st.info(OUT_OF_SEASON)
    return counted


# --- pages ----------------------------------------------------------------------------------


def statistics_view(frame: pd.DataFrame) -> None:
    st.subheader("Totale")
    st.dataframe(styled(data.summary_table(frame), "% Totale"), hide_index=True, width="stretch")
    left, right = st.columns(2)
    for col, title, kind, suffix in (
        (left, "Presenze Campo", data.FIELD, " Campo"),
        (right, "Presenze Palestra", data.GYM, " Palestra"),
    ):
        with col:
            st.subheader(title)
            table = data.summary_table(frame, kind, suffix)
            st.dataframe(styled(table, "% Totale"), hide_index=True, width="stretch")


# Streamlit's default theme colours: sticky cells need an opaque background.
THEMES = {
    "light": {"bg": "#ffffff", "head": "#f0f2f6", "text": "#31333f"},
    "dark": {"bg": "#0e1117", "head": "#262730", "text": "#fafafa"},
}
YEAR_CSS = """
<style>
.year-wrap { max-height: 720px; overflow: auto; border: 1px solid rgba(128,128,128,.3);
  border-radius: 6px; }
.year-table { border-collapse: separate; border-spacing: 0; font-size: 13px;
  min-width: %(width)dpx; }
.year-table th, .year-table td { border-right: 1px solid rgba(128,128,128,.25);
  border-bottom: 1px solid rgba(128,128,128,.2); background: %(bg)s; color: %(text)s;
  height: 30px; min-width: 42px; padding: 4px 6px; text-align: center; white-space: nowrap; }
.year-table th { position: sticky; top: 0; z-index: 3; font-weight: 600; background: %(head)s; }
.year-table .week-start { border-left: 3px solid #ff4b4b; }
.year-table .name { position: sticky; left: 0; min-width: 190px; text-align: left;
  font-weight: 600; z-index: 4; }
.year-table .total { position: sticky; z-index: 4; min-width: 72px; font-weight: 600; }
.year-table th.total, .year-table th.name { z-index: 5; }
.year-table .total-0 { right: 144px; } .year-table .total-1 { right: 72px; }
.year-table .total-2 { right: 0; }
.year-table input { width: 16px; height: 16px; margin: 0; }
</style>
"""


def year_table(matrix: pd.DataFrame, columns: list[data.Column], theme: str = "light") -> str:
    """HTML grid: names pinned left, one checkbox per event, the three shares pinned right."""

    def week(c: data.Column) -> str:
        return " week-start" if c.week_start else ""

    head = ['<th class="name">Nome</th>']
    head += [f'<th class="event{week(c)}">{escape(c.label)}</th>' for c in columns]
    head += [f'<th class="total total-{i}">{name}</th>' for i, name in enumerate(data.SHARE_NAMES)]
    body = []
    for row in matrix.to_dict("records"):
        cells = [f'<td class="name">{escape(str(row["Giocatore"]))}</td>']
        for c in columns:
            value = row.get(c.key)
            box = (
                ""
                if pd.isna(value)
                else f'<input type="checkbox" disabled{" checked" * bool(value)}>'
            )
            cells.append(f'<td class="event{week(c)}">{box}</td>')
        for i, name in enumerate(data.SHARE_NAMES):
            value = row[name]
            cells.append(
                f'<td class="total total-{i}"><span style="{percent_style(value)}">'
                f"{percent(value)}</span></td>"
            )
        body.append(f"<tr>{''.join(cells)}</tr>")
    width = 190 + 42 * len(columns) + 72 * len(data.SHARE_NAMES)  # name, events, shares
    css = YEAR_CSS % {**THEMES.get(theme, THEMES["light"]), "width": width}
    return (
        f'{css}<div class="year-wrap"><table class="year-table">'
        f"<thead><tr>{''.join(head)}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )


def year_view(frame: pd.DataFrame) -> None:
    weeks = data.season_weeks(frame)
    with st.sidebar:
        chosen = st.multiselect(
            "Settimane", weeks, default=weeks[-data.DEFAULT_WEEKS :], format_func=data.week_label
        )
    shown = frame[frame["Settimana"].isin(chosen)]
    if shown.empty:
        st.warning("Nessuna settimana selezionata.")
        return
    matrix = data.year_matrix(shown, frame)
    html = year_table(matrix, data.year_columns(shown), st.context.theme.type or "light")
    st.markdown(html, unsafe_allow_html=True)


def pie(title: str, player: pd.DataFrame, team: pd.DataFrame) -> None:
    chart = (
        alt.Chart(data.pie_frame(player, team), title=title)
        .mark_arc()
        .encode(
            theta="Valore:Q",
            color=alt.Color(
                "Esito:N",
                scale=alt.Scale(domain=data.OUTCOMES, range=[PRESENT_COLOR, ABSENT_COLOR]),
                legend=alt.Legend(title=None, orient="bottom"),
            ),
            column=alt.Column("Gruppo:N", title=None),
            tooltip=["Gruppo:N", "Esito:N", "Valore:Q"],
        )
        .properties(height=110, width=110)
    )
    st.altair_chart(chart)


def player_view(frame: pd.DataFrame) -> None:
    names = frame.drop_duplicates("player_id").sort_values("rango")
    ids = names["player_id"].to_list()
    label = dict(zip(ids, names["Giocatore"], strict=True))
    chosen = st.selectbox("Giocatore", ids, format_func=lambda pid: label[pid])
    one = frame[frame["player_id"] == chosen]
    st.dataframe(styled(data.kind_table(one), "%"), hide_index=True, width="stretch")
    cols = st.columns(3)
    for col, title, kind in (
        (cols[0], "Totale", None),
        (cols[1], "Campo", data.FIELD),
        (cols[2], "Palestra", data.GYM),
    ):
        with col:
            pie(title, data.of_kind(one, kind), data.of_kind(frame, kind))
    st.dataframe(
        data.player_events(one),
        hide_index=True,
        width="stretch",
        column_config={"Presente": st.column_config.CheckboxColumn("Presente")},
    )


async def _matches_with_scores(
    session: AsyncSession, start: date, end: date, kinds: list[str]
) -> list[tuple[Match, tuple[int, int]]]:
    found = await matches.matches_between(session, start, end, kinds)
    return [(m, await matches.match_score(session, m)) for m in found]


def matches_view(season: Season | None, ids: list[int], names: dict[int, str]) -> None:
    with st.sidebar:
        kinds = st.multiselect(
            "Tipo partita",
            matches.KINDS,
            default=matches.KINDS,
            format_func=matches.KIND_LABELS.__getitem__,
        )
    period = chosen_period(season, season_only=False)
    if period is None:
        return
    start, end = period
    st.caption(f"{fmt_date(start)} – {fmt_date(end)}")
    stats = query(lambda s: matches.player_game_stats(s, start, end, kinds))
    table = data.game_table(stats, ids)
    if table.empty:
        st.warning("Nessuna partita con questi filtri.")
        return
    st.subheader("Classifica")
    st.dataframe(table, hide_index=True, width="stretch")

    st.subheader("Partita")
    found = query(lambda s: _matches_with_scores(s, start, end, kinds))
    labels = {m.id: data.match_label(m, score) for m, score in found}
    chosen = st.selectbox("Partita", list(labels), format_func=labels.__getitem__)
    if chosen is None:
        return
    points = query(lambda s: matches.match_points(s, chosen))
    st.dataframe(data.match_grid(points, names), hide_index=True, width="stretch")
    st.dataframe(
        data.point_table(points, names),
        hide_index=True,
        width="stretch",
        column_config={"Segnato": st.column_config.CheckboxColumn("Segnato")},
    )


def main() -> None:
    st.title("Statistiche presenze")
    season = query(schedule.get_season)
    everyone = query(roster.athletes)
    names = {p.id: p.full_name for p in everyone}
    with st.sidebar:
        page = st.radio("Pagina", PAGES)
        ids = st.multiselect(
            "Persone", list(names), default=list(names), format_func=lambda pid: names[pid]
        )
    if page == MATCHES:
        matches_view(season, ids, names)
        return
    with st.sidebar:
        kinds = st.multiselect("Tipo evento", data.KINDS, default=data.KINDS)
    period = chosen_period(season) if page == STATS else schedule.season_period(season, today())
    if period is None:
        return
    start, end = period
    st.caption(f"{fmt_date(start)} – {fmt_date(end)}")
    frame = data.select(events(start, end), ids, kinds)
    if frame.empty:
        st.warning("Nessun dato con questi filtri.")
        return
    metrics(frame)
    {STATS: statistics_view, YEAR: year_view, PLAYER: player_view}[page](frame)
