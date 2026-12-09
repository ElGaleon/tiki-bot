"""/mie_stats: one player's field and gym totals over the season so far."""

from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, STRANGER, World
from ultimate_bot.db.models import MATCH_TRAINING, Match, MatchPoint, PointEvent
from ultimate_bot.features.schedule import service as schedule

STATS = "attendance-stats"
MINE = "Statistiche personali"
PERIOD = "Periodo delle statistiche personali"
WHO = "Chi può vedere le statistiche personali"
THURSDAYS = [date(2026, 11, d) for d in (5, 12, 19, 26)]


async def _november(world: World) -> None:
    """Season from 1 Nov; four Thursday trainings: Mario misses one, Luca never votes."""
    world.at("2026-11-01 08:00")
    async with world.db.begin() as db:
        await schedule.set_season(db, date(2026, 11, 1), date(2027, 6, 30), date(2026, 11, 1))
    await world.setup_topics()
    await world.register(MARIO)
    await world.register(LUCA)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    for day in THURSDAYS:
        await world.open_day(day)
        if day != THURSDAYS[1]:
            await world.present(MARIO, (await world.only_session(day)).id)
        await world.close_poll()
    world.at("2026-11-30 10:00")


@covers(STATS, MINE, "Giocatore a metà stagione")
async def test_my_stats_in_private(world: World) -> None:
    await _november(world)
    await world.photo(MARIO)
    await world.say(MARIO, "/mie_stats")
    reply = world.last_private(MARIO).text
    assert "Rossi Mario" in reply and "01/11/2026 – 30/11/2026" in reply
    assert "3/4 allenamenti (75%)" in reply and "1 check-in" in reply
    assert "Bianchi" not in reply


@covers(STATS, MINE, "Non votanti e correzioni")
async def test_my_stats_in_group_with_correction(world: World) -> None:
    await _november(world)
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "05/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Luca", world.last_private(ADMIN))
    await world.say(LUCA, "/mie_stats", chat="group", thread="generale")
    assert "1/4 allenamenti (25%)" in world.topic("generale")[-1].text


@covers(STATS, PERIOD, "Stagione non ancora iniziata")
async def test_my_stats_before_season(world: World) -> None:
    world.at("2027-08-15 10:00")
    async with world.db.begin() as db:
        await schedule.set_season(db, date(2027, 9, 1), date(2028, 6, 30), date(2027, 8, 15))
    await world.register(MARIO)
    await world.say(MARIO, "/mie_stats")
    assert "fuori stagione" in world.last_private(MARIO).text


@covers(STATS, WHO, "Utente non registrato")
async def test_my_stats_unregistered(world: World) -> None:
    await world.say(STRANGER, "/mie_stats")
    reply = world.last_private(STRANGER).text
    assert "/registrami" in reply and "Campo" not in reply


@covers(STATS, WHO, "Staff")
async def test_my_stats_staff(world: World) -> None:
    await world.register(GIULIA, staff=True)
    await world.say(GIULIA, "/mie_stats")
    assert "staff" in world.last_private(GIULIA).text.lower()


GAME = "Statistiche di gioco in /mie_stats"


@covers("match-stats", GAME, "Giocatore con partite")
async def test_my_stats_with_games(world: World) -> None:
    await _november(world)
    async with world.db.begin() as db:
        mario = await world.player(MARIO)
        assert mario is not None
        for day, codes in ((5, ["M", "A"]), (12, ["D", "E"]), (19, ["M"])):
            match = Match(kind=MATCH_TRAINING, date=date(2026, 11, day), finished=True)
            db.add(match)
            await db.flush()
            point = MatchPoint(match_id=match.id, number=1)
            db.add(point)
            await db.flush()
            db.add_all(PointEvent(point_id=point.id, player_id=mario.id, code=c) for c in codes)
    await world.say(MARIO, "/mie_stats")
    reply = world.last_private(MARIO).text
    assert "3 partite – 2 mete, 1 assist, 1 difese" in reply
    assert "+/-: +3 (1,0 a partita)" in reply


@covers("match-stats", GAME, "Giocatore senza partite")
async def test_my_stats_without_games(world: World) -> None:
    await _november(world)
    await world.say(MARIO, "/mie_stats")
    assert "nessuna statistica di gioco" in world.last_private(MARIO).text
