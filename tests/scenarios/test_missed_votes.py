from datetime import date

from sqlalchemy import select

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, User, World
from ultimate_bot.db.models import EquipmentDuty, Player

FIELD = "field-attendance"
PASTRY = "pastry-duty"
DUTY = "equipment-duty"
STRIKE = "Strike per mancata risposta"
MESSAGE = "Messaggio dei non votanti"
EXTRA = "Responsabili extra da correzione admin"
KEPT = "Persistenza dei responsabili extra"
THU = date(2026, 11, 26)
SARA = User(6, "Sara", "Neri")
PAOLO = User(7, "Paolo", "Gialli")


async def _day(world: World, *extra_players: User) -> int:
    await world.setup_topics()
    for u in extra_players:
        world.tg.chats[u.id] = {"id": u.id, "type": "private", "first_name": u.first_name}
    for u in (MARIO, LUCA, GIULIA, *extra_players):
        await world.register(u)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    return (await world.only_session(THU)).id


async def _strikes(world: World, user: User) -> int:
    player = await world.player(user)
    assert player is not None
    return player.missed_votes


async def _set_strikes(world: World, user: User, value: int) -> None:
    async with world.db.begin() as db:
        player = (
            await db.execute(select(Player).where(Player.telegram_user_id == user.id))
        ).scalar_one()
        player.missed_votes = value


async def _duty(world: World, session_id: int) -> dict[str, bool]:
    """Last name -> extra flag of the players on duty."""
    async with world.db() as db:
        rows = await db.execute(
            select(Player.last_name, EquipmentDuty.extra)
            .join(EquipmentDuty, EquipmentDuty.player_id == Player.id)
            .where(EquipmentDuty.session_id == session_id)
        )
        return dict(rows.all())  # type: ignore[arg-type]


async def _admin_toggles(world: World, user: User) -> None:
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    await world.click(ADMIN, user.first_name, world.last_private(ADMIN))


@covers(FIELD, STRIKE, "Giocatore che non vota")
@covers(FIELD, MESSAGE, "Due non votanti")
@covers(PASTRY, "Ingresso automatico per mancate risposte", "Secondo strike")
async def test_non_voters_get_a_strike_and_one_message(world: World) -> None:
    sid = await _day(world)
    await world.present(GIULIA, sid)
    await _set_strikes(world, MARIO, 1)
    await world.close_poll()
    assert await _strikes(world, MARIO) == 2 and await _strikes(world, LUCA) == 1
    assert await _strikes(world, GIULIA) == 0
    text = world.topic("campo")[-1].text
    assert "Rossi Mario" in text and "(2/3)" in text and "Bianchi Luca" in text and "(1/3)" in text
    assert "lista paste" not in text
    await world.say(MARIO, "/paste")
    assert "Rossi Mario" not in world.last_private(MARIO).text


@covers(PASTRY, "Ingresso automatico per mancate risposte", "Terzo strike")
async def test_third_strike_goes_to_pastry_list(world: World) -> None:
    sid = await _day(world)
    await world.present(LUCA, sid)
    await world.present(GIULIA, sid)
    await _set_strikes(world, MARIO, 2)
    await world.close_poll()
    assert await _strikes(world, MARIO) == 0
    await world.say(LUCA, "/paste")
    assert "Rossi Mario (sondaggio)" in world.last_private(LUCA).text
    text = world.topic("campo")[-1].text
    assert "(3/3)" in text and "lista paste" in text


@covers(FIELD, MESSAGE, "Tutti hanno risposto")
@covers(FIELD, STRIKE, "Correzione admin prima della chiusura")
@covers(DUTY, EXTRA, "Correzione prima della chiusura")
async def test_everyone_answered_or_corrected_before_close(world: World) -> None:
    sid = await _day(world)
    await world.present(MARIO, sid)
    await world.absent(LUCA, sid)
    world.at("2026-11-26 14:00")
    await _admin_toggles(world, GIULIA)
    before = len(world.topic("campo"))
    await world.close_poll()
    assert [await _strikes(world, u) for u in (MARIO, LUCA, GIULIA)] == [0, 0, 0]
    assert all(not extra for extra in (await _duty(world, sid)).values())
    assert len(world.topic("campo")) == before + 1  # only the duty message


@covers(FIELD, STRIKE, "Staff senza voto")
async def test_staff_gets_no_strike(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO)
    await world.register(GIULIA, staff=True)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    await world.close_poll()
    assert await _strikes(world, GIULIA) == 0 and await _strikes(world, MARIO) == 1


@covers(FIELD, STRIKE, "Allenamento annullato")
async def test_cancelled_session_gives_no_strike(world: World) -> None:
    await _day(world)
    await world.cancel_session("26/11")
    await world.close_poll()
    assert await _strikes(world, MARIO) == 0


@covers(FIELD, STRIKE, "Riavvio dopo la chiusura")
async def test_restart_does_not_repeat_strikes(world: World) -> None:
    await _day(world)
    await world.close_poll()
    world.at("2026-11-26 16:00")
    await world.restart()
    assert await _strikes(world, MARIO) == 1


@covers(DUTY, EXTRA, "Aggiunta dopo la chiusura")
@covers(DUTY, KEPT, "Presenza tolta poi", "Ricalcolo")
async def test_late_admin_add_is_extra_and_kept(world: World) -> None:
    sid = await _day(world, SARA, PAOLO)
    for u in (MARIO, LUCA, SARA, PAOLO):
        await world.present(u, sid)
    await world.close_poll()
    assert len(await _duty(world, sid)) == 4
    world.at("2026-11-26 15:10")
    await _admin_toggles(world, GIULIA)
    duty = await _duty(world, sid)
    assert len(duty) == 5 and duty["Verdi"] is True
    assert "Verdi Giulia" in world.topic("campo")[-1].text
    assert await _strikes(world, GIULIA) == 1  # the strike stays

    await _admin_toggles(world, GIULIA)  # presence removed again
    assert (await _duty(world, sid))["Verdi"] is True

    await world.say(ADMIN, "/responsabili")
    duty = await _duty(world, sid)
    assert len(duty) == 5 and duty["Verdi"] is True


@covers(DUTY, EXTRA, "Giocatore che aveva votato assente")
async def test_voted_absent_then_added_is_not_extra(world: World) -> None:
    sid = await _day(world)
    await world.absent(GIULIA, sid)
    await world.close_poll()
    world.at("2026-11-26 15:10")
    await _admin_toggles(world, GIULIA)
    assert not (await _duty(world, sid)).get("Verdi", False)


MANUAL = "Aggiunta manuale di un responsabile extra"


@covers(DUTY, MANUAL, "Giocatore presente aggiunto")
async def test_admin_adds_extra_manually(world: World) -> None:
    sid = await _day(world)
    await world.present(MARIO, sid)
    await world.present(LUCA, sid)
    await world.close_poll()
    await world.say(ADMIN, "/responsabile_extra")
    await world.click(ADMIN, "Verdi Giulia", world.last_private(ADMIN))
    assert (await _duty(world, sid))["Verdi"] is True
    assert "Verdi Giulia" in world.topic("campo")[-1].text
    assert await _strikes(world, GIULIA) == 1


@covers(DUTY, MANUAL, "Nessun allenamento tenuto")
async def test_manual_extra_without_training(world: World) -> None:
    await world.say(ADMIN, "/responsabile_extra")
    assert "Nessun allenamento" in world.last_private(ADMIN).text


@covers(DUTY, MANUAL, "Non admin")
async def test_manual_extra_refused_to_players(world: World) -> None:
    await world.say(MARIO, "/responsabile_extra")
    assert "riservato" in world.last_private(MARIO).text
