import os
import socket
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import httpx
import pandas as pd
import pytest
from pydantic import SecretStr
from streamlit.testing.v1 import AppTest

from tests.scenarios.coverage import covers
from tests.scenarios.world import LUCA, MARIO, STRANGER, User, World
from ultimate_bot.dashboard import data, views
from ultimate_bot.dashboard.__main__ import APP
from ultimate_bot.db.models import (
    LINE_OFFENSE,
    MATCH_TOURNAMENT,
    MATCH_TRAINING,
    Match,
    MatchPoint,
    Player,
    PointEvent,
    PointPlayer,
    TrainingSession,
)
from ultimate_bot.features.schedule import service as schedule

CAP = "stats-site"
TOKEN = "t" * 40
NOV_26, DEC_3 = date(2026, 11, 26), date(2026, 12, 3)


def configure(world: World) -> None:
    world.ctx.settings.stats_base_url = "https://statistiche.example.com/"
    world.ctx.settings.stats_token = SecretStr(TOKEN)


async def two_weeks(world: World) -> None:
    """Thu 26/11: Mario present. Thu 3/12: Mario and Luca present, Luca at the gym."""
    await world.setup_topics()
    for u in (MARIO, LUCA):
        await world.register(u)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    for day, present in ((NOV_26, (MARIO,)), (DEC_3, (MARIO, LUCA))):
        await world.open_day(day)
        sid = (await world.only_session(day)).id
        for u in present:
            await world.present(u, sid)
        await world.close_poll()
    await world.photo(LUCA)


async def events(world: World, start: date, end: date) -> pd.DataFrame:
    async with world.db() as db:
        return await data.load_events(db, start, end, world.clock.now().date())


async def player_id(world: World, user: User) -> int:
    player = await world.player(user)
    assert player is not None
    return player.id


@covers(CAP, "Link al sito", "Giocatore registrato")
async def test_registered_player_gets_link(world: World) -> None:
    configure(world)
    await world.register(MARIO)
    await world.say(MARIO, "/sito")
    assert f'href="https://statistiche.example.com/s/{TOKEN}/"' in world.last_private(MARIO).text


@covers(CAP, "Link al sito", "Utente non registrato")
async def test_unregistered_user_gets_no_link(world: World) -> None:
    configure(world)
    await world.say(STRANGER, "/sito")
    reply = world.last_private(STRANGER).text
    assert "/registrami" in reply and TOKEN not in reply


@covers(CAP, "Link al sito", "Comando nel gruppo")
async def test_group_command_hides_link(world: World) -> None:
    configure(world)
    await world.setup_topics()
    await world.register(MARIO)
    await world.say(MARIO, "/sito", chat="group", thread="generale")
    reply = world.topic("generale")[-1].text
    assert "privato" in reply and TOKEN not in reply


@covers(CAP, "Link al sito", "Sito non configurato")
async def test_site_not_configured(world: World) -> None:
    await world.register(MARIO)
    await world.say(MARIO, "/sito")
    assert "non è disponibile" in world.last_private(MARIO).text


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@covers(CAP, "Accesso con link segreto", "Token sbagliato")
def test_server_only_answers_under_the_secret_path(tmp_path: Path) -> None:
    port = free_port()
    env = {
        **os.environ,
        "STATS_TOKEN": TOKEN,
        "DATABASE_URL": f"sqlite+aiosqlite:///{tmp_path}/bot.db",
        "STREAMLIT_SERVER_PORT": str(port),
        "STREAMLIT_SERVER_ADDRESS": "127.0.0.1",
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "ultimate_bot.dashboard"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                if httpx.get(f"{base}/s/{TOKEN}/_stcore/health").status_code == 200:
                    break
            except httpx.TransportError:
                pass
            assert time.monotonic() < deadline, "dashboard did not start"
            time.sleep(0.3)
        assert httpx.get(f"{base}/s/{TOKEN}/").status_code == 200
        for path in ("/", "/s/" + "x" * 40 + "/", "/_stcore/health", f"/s/{TOKEN[:-1]}/"):
            assert httpx.get(base + path).status_code == 404, path
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def test_launcher_refuses_short_token(monkeypatch: pytest.MonkeyPatch) -> None:
    from ultimate_bot.dashboard.__main__ import main

    monkeypatch.setenv("STATS_TOKEN", "short")
    with pytest.raises(SystemExit, match="at least"):
        main()


@pytest.fixture
def dashboard_db(world: World, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv("DATABASE_URL", world.db_url)
    return world


def site() -> AppTest:
    return AppTest.from_file(str(APP), default_timeout=30).run()


TOTALE = ["Giocatore", "Presenze", "Assenze", "Eventi", "% Totale"]


@covers(CAP, "Pagine del sito", "Menu")
@covers(CAP, "Statistiche di squadra", "Ultime settimane")
@covers(CAP, "Eventi contati", "Mai in palestra")
async def test_link_opens_statistics_of_last_four_weeks(dashboard_db: World) -> None:
    await two_weeks(dashboard_db)
    app = site()
    assert not app.exception, app.exception
    assert app.title[0].value == "Statistiche presenze"
    page = app.sidebar.radio[0]
    assert page.options == views.PAGES and page.value == "Statistiche"
    assert app.sidebar.radio[1].value == data.LAST_WEEKS and app.sidebar.number_input[0].value == 4
    assert app.caption[0].value == "05/11/2026 – 03/12/2026"
    assert [m.value for m in app.metric] == ["19.0%", "75.0%", "5.9%"]
    totale = app.dataframe[0].value
    assert list(totale.columns) == TOTALE
    assert totale.values.tolist() == [
        ["Rossi Mario", 2, 8, 10, 20.0], ["Bianchi Luca", 2, 9, 11, 18.2]
    ]  # fmt: skip
    gym = app.dataframe[2].value  # Mario never went: every finished week is missed
    assert gym.values.tolist()[-1] == ["Rossi Mario", 0, 8, 8, 0.0]


@pytest.mark.parametrize("page", views.PAGES)
async def test_every_page_renders(dashboard_db: World, page: str) -> None:
    await two_weeks(dashboard_db)
    app = site()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception, app.exception
    if page != views.MATCHES:  # match stats have no attendance metrics
        assert len(app.metric) == 3


EVENTS = "Eventi contati"


async def finished_gym_week(world: World) -> None:
    """Luca at the gym Thu 3/12 (from two_weeks), Fri 4/12 and Sat 5/12; then Tue 8/12."""
    for day in ("2026-12-04 10:00", "2026-12-05 10:00"):
        world.at(day)
        await world.photo(LUCA)
    world.at("2026-12-08 10:00")


@covers(CAP, EVENTS, "Check-in oltre l'obiettivo")
async def test_gym_slots_cap_at_two(world: World) -> None:
    await two_weeks(world)
    await finished_gym_week(world)
    frame = await events(world, date(2026, 11, 30), date(2026, 12, 6))
    gym = data.summary_table(frame, data.GYM, " Palestra")
    assert list(gym.columns) == ["Giocatore", "Presenze Palestra", "Assenze Palestra", "Eventi",
                                 "% Totale"]  # fmt: skip
    assert gym.values.tolist() == [["Bianchi Luca", 2, 0, 2, 100.0], ["Rossi Mario", 0, 2, 2, 0.0]]


@covers(CAP, EVENTS, "Settimana in corso")
async def test_current_week_counts_only_gym_presences(world: World) -> None:
    await two_weeks(world)
    frame = data.of_kind(await events(world, date(2026, 11, 30), DEC_3), data.GYM)
    assert frame[["Giocatore", "Presente"]].values.tolist() == [["Bianchi Luca", True]]


@covers(CAP, EVENTS, "Allenamenti prima della registrazione")
def test_trainings_before_registration_count() -> None:
    player = Player(id=1, first_name="Mario", last_name="Rossi", joined_on=date(2026, 12, 1))
    days = (date(2026, 11, 23), NOV_26, DEC_3)
    trainings = [TrainingSession(id=i, date=d) for i, d in enumerate(days, 1)]
    frame = data.event_rows([player], trainings, {(1, 1): True}, {}, [], date(2026, 12, 8))
    assert frame[["Data", "Presente"]].values.tolist() == [
        [date(2026, 11, 23), True], [NOV_26, False], [DEC_3, False]
    ]  # fmt: skip


STATS = "Statistiche di squadra"


@covers(CAP, STATS, "Periodo scelto")
async def test_statistics_chosen_range(world: World) -> None:
    await two_weeks(world)
    frame = await events(world, date(2026, 12, 1), DEC_3)
    assert data.summary_table(frame).values.tolist() == [
        ["Bianchi Luca", 2, 0, 2, 100.0], ["Rossi Mario", 1, 0, 1, 100.0]
    ]  # fmt: skip
    field = data.summary_table(frame, data.FIELD, " Campo")
    assert list(field.columns)[1:3] == ["Presenze Campo", "Assenze Campo"]


@covers(CAP, STATS, "Periodo non valido")
def test_statistics_invalid_period() -> None:
    assert data.period_error(DEC_3, NOV_26) is not None
    assert data.period_error(date(2025, 1, 1), DEC_3) is not None
    assert data.period_error(NOV_26, DEC_3) is None


@covers(CAP, STATS, "Stagione")
async def test_statistics_whole_season(world: World) -> None:
    async with world.db.begin() as db:
        season = await schedule.set_season(db, date(2026, 9, 1), date(2027, 6, 30), DEC_3)
    assert schedule.season_period(season, DEC_3) == (date(2026, 9, 1), DEC_3)
    assert schedule.season_period(None, DEC_3) == (date(2025, 12, 3), DEC_3)
    assert data.last_weeks(DEC_3, 4) == (date(2026, 11, 5), DEC_3)


@covers(CAP, STATS, "Filtro persone")
async def test_statistics_people_filter(world: World) -> None:
    await two_weeks(world)
    luca = await player_id(world, LUCA)
    frame = data.select(await events(world, NOV_26, DEC_3), {luca}, data.KINDS)
    assert set(frame["Giocatore"]) == {"Bianchi Luca"}
    assert data.share(frame) == 40.0


@covers(CAP, STATS, "Filtro tipo evento")
async def test_statistics_kind_filter(world: World) -> None:
    await two_weeks(world)
    frame = await events(world, NOV_26, DEC_3)
    field_only = data.select(frame, set(frame["player_id"]), [data.FIELD])
    assert data.share(field_only) == 75.0


@covers(CAP, "Presenze della stagione", "Griglia della settimana")
async def test_year_grid(world: World) -> None:
    await two_weeks(world)
    await finished_gym_week(world)
    frame = await events(world, NOV_26, date(2026, 12, 8))
    columns = data.year_columns(frame)
    assert [(c.label, c.week_start) for c in columns] == [
        ("26/11", False), ("Pal", False), ("Pal", False), ("03/12", True), ("Pal", False),
        ("Pal", False),
    ]  # fmt: skip
    week = frame[frame["Settimana"] == date(2026, 11, 30)]
    matrix = data.year_matrix(week, frame)
    keys = [c.key for c in data.year_columns(week)]
    assert matrix[["Giocatore", *keys]].values.tolist() == [
        ["Bianchi Luca", True, True, True], ["Rossi Mario", True, False, False]
    ]  # fmt: skip
    assert matrix[data.SHARE_NAMES].values.tolist() == [[50.0, 50.0, 50.0], [33.3, 100.0, 0.0]]
    html = views.year_table(matrix, data.year_columns(week))
    assert html.count("checked") == 4 and "Bianchi Luca" in html


@covers(CAP, "Scheda del giocatore", "Scheda")
async def test_player_card(world: World) -> None:
    await two_weeks(world)
    luca = await player_id(world, LUCA)
    one = data.select(await events(world, NOV_26, DEC_3), {luca}, data.KINDS)
    assert data.kind_table(one).values.tolist() == [
        ["Allenamento", 1, 1, 2, 50.0], ["Palestra", 1, 2, 3, 33.3]
    ]  # fmt: skip
    assert data.player_events(one).values.tolist()[:2] == [
        ["30/11/2026", "Palestra", "Settimana 30/11 – 06/12", True],
        ["03/12/2026", "Allenamento", "03/12", True],
    ]


def test_site_lists_players_by_surname() -> None:
    joined = date(2026, 11, 1)
    players = [  # roster order: by surname
        Player(id=1, first_name="Zeno", last_name="Alfa", joined_on=joined),
        Player(id=2, first_name="Anna", last_name="Zeta", joined_on=joined),
    ]
    frame = data.event_rows(
        players, [TrainingSession(id=1, date=NOV_26)], {(1, 1): True, (2, 1): True}, {}, [], DEC_3
    )
    assert data.summary_table(frame)["Giocatore"].tolist() == ["Alfa Zeno", "Zeta Anna"]
    assert data.year_matrix(frame, frame)["Giocatore"].tolist() == ["Alfa Zeno", "Zeta Anna"]


GAME = "match-stats"
MATCHES_PAGE = "Pagina Partite sul sito"


async def add_game(
    world: World, kind: str, day: date, points: list[list[tuple[User, str]]], **fields: object
) -> None:
    async with world.db.begin() as db:
        match = Match(kind=kind, date=day, finished=True, **fields)
        db.add(match)
        await db.flush()
        for number, events in enumerate(points, start=1):
            point = MatchPoint(match_id=match.id, number=number, line=LINE_OFFENSE)
            db.add(point)
            await db.flush()
            for user, code in events:
                pid = await player_id(world, user)
                db.add(PointEvent(point_id=point.id, player_id=pid, code=code))
            for user in {user for user, _ in events}:
                db.add(PointPlayer(point_id=point.id, player_id=await player_id(world, user)))


async def games(world: World) -> AppTest:
    await two_weeks(world)
    await add_game(
        world,
        MATCH_TOURNAMENT,
        NOV_26,
        [[(MARIO, "M"), (LUCA, "A")], [(LUCA, "E")]],
        tournament="SerieA",
        opponent="Padova",
    )
    await add_game(world, MATCH_TRAINING, DEC_3, [[(LUCA, "D"), (LUCA, "M")]])
    app = site()
    app.sidebar.radio[0].set_value(views.MATCHES).run()
    return app


@covers(GAME, MATCHES_PAGE, "Classifica dei tornei")
async def test_matches_leaderboard_by_kind(dashboard_db: World) -> None:
    app = await games(dashboard_db)
    board = app.dataframe[0].value
    assert board["Giocatore"].tolist() == ["Bianchi Luca", "Rossi Mario"]  # +2 then +1
    app.sidebar.multiselect[1].set_value([MATCH_TOURNAMENT]).run()
    board = app.dataframe[0].value
    rows = board[["Giocatore", "Partite", "+", "-", "+/-"]].values.tolist()
    assert rows == [["Rossi Mario", 1, 1, 0, 1], ["Bianchi Luca", 1, 1, -2, -1]]


@covers(GAME, MATCHES_PAGE, "Dettaglio partita")
async def test_match_detail(dashboard_db: World) -> None:
    app = await games(dashboard_db)
    picker = app.selectbox[0]
    tournament = next(o for o in picker.options if "Padova" in o)
    assert tournament == "26/11/2026 · Torneo – SerieA – Padova · 1–1"
    picker.set_value(next(k for k in picker.options if k == tournament)).run()
    assert not app.exception, app.exception
    grid = app.dataframe[1].value
    assert grid.values.tolist() == [["Bianchi Luca", "A", "E"], ["Rossi Mario", "M", ""]]
    points = app.dataframe[2].value
    assert points["Segnato"].tolist() == [True, False]
