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
from ultimate_bot.dashboard import data
from ultimate_bot.dashboard.__main__ import APP
from ultimate_bot.features.schedule import service as schedule
from ultimate_bot.features.stats import service as stats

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


async def sheet(world: World, first: date) -> stats.AttendanceSheet:
    end = data.Month(first, first, None).end
    async with world.db() as db:
        return await stats.attendance_sheet(db, first, end, world.clock.now().date())


async def statistics(
    world: World, start: date, end: date, ids: set[int] | None = None
) -> data.StatisticsData:
    async with world.db() as db:
        return await data.statistics_data(db, start, end, world.clock.now().date(), ids or set())


async def player_id(world: World, user: User) -> int:
    player = await world.player(user)
    assert player is not None
    return player.id


def row(frame: pd.DataFrame, name: str) -> list[str]:
    return [str(v) for v in frame.loc[name]]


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


def run_page(name: str) -> None:
    from ultimate_bot.dashboard import views

    getattr(views, name)()


@pytest.fixture
def dashboard_db(world: World, monkeypatch: pytest.MonkeyPatch) -> World:
    monkeypatch.setenv("DATABASE_URL", world.db_url)
    return world


@covers(CAP, "Pagine del sito", "Menu")
async def test_link_opens_field_register_with_menu(dashboard_db: World) -> None:
    await two_weeks(dashboard_db)
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value == "🥏 Presenze campo"
    assert app.subheader[0].value == "dicembre 2026"
    from ultimate_bot.dashboard.views import PAGES

    assert [title for title, _, _ in PAGES] == [
        "Presenze campo", "Presenze palestra", "Statistiche", "Giocatore"
    ]  # fmt: skip


@pytest.mark.parametrize("page", ["gym_page", "statistics_page", "player_page"])
async def test_every_page_renders(dashboard_db: World, page: str) -> None:
    await two_weeks(dashboard_db)
    app = AppTest.from_function(run_page, args=(page,), default_timeout=30).run()
    assert not app.exception, app.exception


async def test_month_buttons_move_both_registers(dashboard_db: World) -> None:
    await two_weeks(dashboard_db)
    app = AppTest.from_function(run_page, args=("field_page",), default_timeout=30).run()
    app.button[0].click().run()  # ← novembre 2026
    assert app.subheader[0].value == "novembre 2026"
    assert app.button[1].disabled is False  # dicembre is reachable again
    assert "1 allenamenti" in app.caption[0].value


STATS = "Statistiche con filtri"


@covers(CAP, STATS, "Mese corrente")
async def test_statistics_default_is_current_month(world: World) -> None:
    await two_weeks(world)
    default_label, (start, end) = next(iter(data.shortcuts(DEC_3, None).items()))
    assert default_label == "Mese corrente" and (start, end) == (date(2026, 12, 1), DEC_3)
    result = await statistics(world, start, end)
    field = data.leaderboard_frame(result.rows, "presenze", field=True)
    assert field.to_dict("records") == [
        {"Giocatore": "Luca Bianchi", "Presenze": "1/1", "%": "100%"},
        {"Giocatore": "Mario Rossi", "Presenze": "1/1", "%": "100%"},
    ]


@covers(CAP, STATS, "Periodo scelto")
async def test_statistics_chosen_period(world: World) -> None:
    await two_weeks(world)
    result = await statistics(world, date(2026, 11, 1), DEC_3)
    field = data.leaderboard_frame(result.rows, "presenze", field=True)
    assert field["Presenze"].tolist() == ["2/2", "1/2"]
    assert field["Giocatore"].tolist() == ["Mario Rossi", "Luca Bianchi"]
    assert data.field_team_line(result.rows) == "Squadra: 3/4 · presenza 75%"


@covers(CAP, STATS, "Periodo non valido")
def test_statistics_invalid_period() -> None:
    assert data.period_error(DEC_3, NOV_26) is not None
    assert data.period_error(date(2025, 1, 1), DEC_3) is not None
    assert data.period_error(NOV_26, DEC_3) is None


@covers(CAP, STATS, "Stagione")
async def test_statistics_season_shortcut(world: World) -> None:
    async with world.db.begin() as db:
        season = await schedule.set_season(db, date(2026, 9, 1), date(2027, 6, 30), DEC_3)
    assert data.shortcuts(DEC_3, season)["Stagione"] == (date(2026, 9, 1), DEC_3)
    assert "Stagione" not in data.shortcuts(date(2026, 8, 1), season)


@covers(CAP, STATS, "Filtro giocatori")
async def test_statistics_player_filter(world: World) -> None:
    await two_weeks(world)
    luca = await player_id(world, LUCA)
    result = await statistics(world, date(2026, 11, 23), date(2026, 12, 6), {luca})
    assert [r.player.first_name for r in result.rows] == ["Luca"]
    assert result.field_weeks == [(date(2026, 11, 23), 0), (date(2026, 11, 30), 1)]
    assert result.gym_weeks == [(date(2026, 11, 23), 0), (date(2026, 11, 30), 1)]


@covers(CAP, STATS, "Ordinamento per nome")
async def test_statistics_sort_by_name(world: World) -> None:
    await two_weeks(world)
    rows = (await statistics(world, date(2026, 11, 1), DEC_3)).rows
    assert data.leaderboard_frame(rows, "nome", field=True)["Giocatore"].tolist() == [
        "Luca Bianchi", "Mario Rossi"
    ]  # fmt: skip


@covers(CAP, "Storico del giocatore", "Storico")
async def test_player_history(world: World) -> None:
    await two_weeks(world)
    luca = await world.player(LUCA)
    assert luca is not None
    async with world.db() as db:
        history = await stats.player_history(db, luca, date(2026, 11, 1), DEC_3, DEC_3)
    assert data.history_frame(history).to_dict("records") == [
        {"Data": "26/11/2026", "Orario": "20:00–22:00", "Luogo": "Parco Nord",
         "Presenza": "❌ Assente"},
        {"Data": "03/12/2026", "Orario": "20:00–22:00", "Luogo": "Parco Nord",
         "Presenza": "✅ Presente"},
    ]  # fmt: skip
    assert history.gym_dates == [DEC_3]


@covers(CAP, "Andamento nel tempo", "Grafico settimanale")
async def test_weekly_chart_series(world: World) -> None:
    await two_weeks(world)
    result = await statistics(world, date(2026, 11, 23), date(2026, 12, 6))
    assert result.field_weeks == [(date(2026, 11, 23), 1), (date(2026, 11, 30), 2)]
    frame = data.weekly_frame(result.field_weeks, "Presenze")
    assert frame["Presenze"].tolist() == [1, 2]


FIELD = "Presenze campo mensili"
GYM = "Presenze palestra mensili"
SUMMARY = "Riepilogo del mese"


async def gym_week(world: World) -> None:
    """Luca at the gym Thu 3/12 (from two_weeks), Fri 4/12 and Sat 5/12."""
    for day in ("2026-12-04 10:00", "2026-12-05 10:00"):
        world.at(day)
        await world.photo(LUCA)


@covers(CAP, FIELD, "Presenti a un allenamento")
@covers(CAP, SUMMARY, "Riepilogo campo")
async def test_field_register_and_summary(world: World) -> None:
    await two_weeks(world)
    november = await sheet(world, date(2026, 11, 1))
    frame = data.field_frame(november)
    assert list(frame.columns) == ["gio 26/11 20:00", "Totale", "%"]
    assert row(frame, "Mario Rossi") == ["✅", "1/1", "100%"]
    assert row(frame, "Luca Bianchi") == ["", "0/1", "0%"]
    assert row(frame, data.TEAM) == ["1", "1/2", "50%"]
    assert data.field_summary(november) == (
        "1 allenamenti · media 1.0 presenti per allenamento · presenza di gruppo 50%"
    )


@covers(CAP, GYM, "Palestra della settimana")
@covers(CAP, SUMMARY, "Riepilogo palestra")
async def test_gym_register_and_summary(world: World) -> None:
    await two_weeks(world)
    await gym_week(world)
    frame = data.gym_frame(await sheet(world, date(2026, 12, 1)))
    assert list(frame.columns[:2]) == ["30/11 Pale 1", "30/11 Pale 2"]
    luca = row(frame, "Luca Bianchi")
    assert luca[:2] == ["gio 3", "ven 4 +1"] and luca[-2] == "3"
    assert row(frame, "Mario Rossi")[:2] == ["", ""]
    team = row(frame, data.TEAM)
    assert team[:2] == ["1", "1"] and team[-2] == "3"


@covers(CAP, FIELD, "Navigazione tra i mesi")
def test_month_navigation() -> None:
    november = data.month_nav(date(2026, 11, 1), DEC_3)
    assert (november.prev, november.next) == (date(2026, 10, 1), date(2026, 12, 1))
    assert data.month_nav(date(2026, 12, 1), DEC_3).next is None


@covers(CAP, FIELD, "Mese non valido")
def test_invalid_month_falls_back_to_current() -> None:
    for text in ("2027-05", "boh", "2026-13", None):
        assert data.parse_month(text, DEC_3) == date(2026, 12, 1)
    assert data.parse_month("2026-10", DEC_3) == date(2026, 10, 1)
