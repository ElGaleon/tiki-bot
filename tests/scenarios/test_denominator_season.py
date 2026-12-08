"""Same denominator for everyone, and attendance counted only inside the season."""

from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, LUCA, MARIO, World

STATS = "attendance-stats"
GYM = "gym-attendance"
SCHEDULE = "field-training-schedule"
FIELD_PCT = "Percentuale campo"
IN_SEASON = "Conteggio limitato alla stagione"
THURSDAYS = [date(2026, 11, d) for d in (5, 12, 19, 26)]


async def _november(world: World) -> None:
    """Four Thursday trainings; Mario joins on 1 Nov, Luca on 15 Nov."""
    world.at("2026-11-01 08:00")
    await world.setup_topics()
    await world.register(MARIO)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    for day in THURSDAYS:
        if day == THURSDAYS[2]:
            world.at("2026-11-15 08:00")
            await world.register(LUCA)
        await world.open_day(day)
        sid = (await world.only_session(day)).id
        await world.present(MARIO, sid)
        if day >= THURSDAYS[2]:
            await world.present(LUCA, sid)
        await world.close_poll()
    world.at("2026-11-30 10:00")


@covers(STATS, FIELD_PCT, "Denominatore uguale per tutti")
async def test_late_joiner_has_same_denominator(world: World) -> None:
    await _november(world)
    await world.say(MARIO, "/classifica")
    board = world.last_private(MARIO).text
    assert "Mario Rossi – 4/4 (100%)" in board
    assert "Luca Bianchi – 2/4 (50%)" in board


@covers(STATS, FIELD_PCT, "Correzione su un allenamento prima della registrazione")
async def test_correction_before_joining_stays_within_100(world: World) -> None:
    await _november(world)
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "05/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Luca", world.last_private(ADMIN))
    await world.say(MARIO, "/classifica")
    assert "Luca Bianchi – 3/4 (75%)" in world.last_private(MARIO).text


@covers(GYM, "Percentuale obiettivo settimanale", "Registrazione a metà periodo")
async def test_gym_weeks_same_for_late_joiner(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-16 08:00")
    await world.register(LUCA)
    for d in (16, 17, 23, 24):
        world.at(f"2026-11-{d} 18:00")
        await world.photo(LUCA)
    world.at("2026-12-01 10:00")
    await world.say(LUCA, "/stats 02/11/2026 29/11/2026")
    assert "Luca Bianchi – 4 (obiettivo 50%)" in world.last_private(LUCA).text


async def _season(world: World, start: str, end: str) -> None:
    await world.say(ADMIN, f"/stagione {start} {end}")


@covers(STATS, IN_SEASON, "Mese di inizio stagione")
async def test_leaderboard_starts_with_season(world: World) -> None:
    await _season(world, "15/09/2026", "30/06/2027")
    world.at("2026-09-30 10:00")
    await world.say(MARIO, "/classifica")
    assert "15/09/2026 – 30/09/2026" in world.last_private(MARIO).text


@covers(STATS, IN_SEASON, "Stats a cavallo della fine stagione", "Periodo fuori stagione")
async def test_stats_clipped_to_season(world: World) -> None:
    await _season(world, "01/09/2026", "30/06/2027")
    await world.say(MARIO, "/stats 01/06/2027 31/07/2027")
    assert "01/06/2027 – 30/06/2027" in world.last_private(MARIO).text
    await world.say(MARIO, "/stats 01/07/2027 31/07/2027")
    assert "fuori stagione" in world.last_private(MARIO).text


@covers(STATS, IN_SEASON, "Riepilogo di un mese fuori stagione")
async def test_no_summary_outside_season(world: World) -> None:
    await world.setup_topics()
    await _season(world, "01/09/2026", "30/06/2027")
    sent = len(world.topic("generale"))
    world.at("2027-08-01 09:00")
    await world.run_job("monthly_summary")
    assert len(world.topic("generale")) == sent
    world.at("2027-07-01 09:00")  # June is in season: the summary goes out
    await world.run_job("monthly_summary")
    assert "Riepilogo di giugno" in world.topic("generale")[-1].text


@covers(STATS, "Statistiche per intervallo", "Anno a due cifre")
async def test_stats_two_digit_year(world: World) -> None:
    await world.say(MARIO, "/stats 01/09/26 30/11/26")
    assert "01/09/2026 – 30/11/2026" in world.last_private(MARIO).text


@covers(SCHEDULE, "Stagione", "Anno a due cifre", "Data non valida", "Numero di date sbagliato")
async def test_season_date_entry(world: World) -> None:
    await _season(world, "01/09/26", "30/06/27")
    text = world.last_private(ADMIN).text
    assert "Stagione impostata: 01/09/2026 – 30/06/2027" in text
    assert "Le presenze si contano dal 01/09/2026 al 30/06/2027" in text

    await _season(world, "31/02/2027", "30/06/2027")
    text = world.last_private(ADMIN).text
    assert "Data di inizio non valida: 31/02/2027" in text and "Uso: /stagione" in text

    await world.say(ADMIN, "/stagione 01/09/2026")
    assert world.last_private(ADMIN).text.startswith("Uso: /stagione")

    await world.say(ADMIN, "/stagione")
    assert "01/09/2026 – 30/06/2027" in world.last_private(ADMIN).text  # unchanged
