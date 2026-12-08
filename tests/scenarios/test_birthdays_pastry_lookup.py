from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, LUCA, MARIO, World

BIRTHDAYS = "birthdays"
PASTRY = "pastry-duty"
LOOKUP = "training-lookup"
THU = date(2026, 11, 26)


@covers(BIRTHDAYS, "Auguri automatici", "Un compleanno", "Nessun compleanno")
@covers(PASTRY, "Ingresso automatico per compleanno", "Compleanno")
async def test_birthday_wishes_and_pastry_entry(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO, birth="15/03/1998")
    world.at("2027-03-14 09:00")
    before = len(world.topic("generale"))
    await world.run_job("birthdays")
    assert len(world.topic("generale")) == before  # nobody today
    world.at("2027-03-15 09:00")
    await world.run_job("birthdays")
    wishes = world.topic("generale")[-1].text
    assert "Tanti auguri" in wishes and f"tg://user?id={MARIO.id}" in wishes
    await world.say(LUCA, "/paste")
    assert "Rossi Mario (compleanno)" in world.last_private(LUCA).text


@covers(BIRTHDAYS, "Nati il 29 febbraio", "Anno non bisestile")
async def test_leap_day_birthday(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO, birth="29/02/2000")
    world.at("2027-02-28 09:00")
    await world.run_job("birthdays")
    assert f"tg://user?id={MARIO.id}" in world.topic("generale")[-1].text


@covers(PASTRY, "Gestione manuale da admin", "Penitenza", "Paste portate")
async def test_penance_and_settle(world: World) -> None:
    await world.register(MARIO)
    await world.say(ADMIN, "/paste_aggiungi")
    await world.click(ADMIN, "Mario", world.last_private(ADMIN))
    await world.say(ADMIN, "ritardo")
    await world.say(LUCA, "/paste")
    assert "Rossi Mario (ritardo)" in world.last_private(LUCA).text
    await world.say(ADMIN, "/paste_fatto")
    await world.click(ADMIN, "Mario", world.last_private(ADMIN))
    await world.say(LUCA, "/paste")
    assert "Nessuno deve portare le paste" in world.last_private(LUCA).text


@covers(PASTRY, "Consultazione e promemoria", "Promemoria all'allenamento", "Lista vuota")
async def test_pastry_reminder_in_poll_message(world: World) -> None:
    await world.setup_topics()
    for u in (MARIO, LUCA):
        await world.register(u)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.add_recurring("ven 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    assert "Paste da portare" not in world.topic("campo")[-2].text
    for name in ("Mario", "Luca"):
        await world.say(ADMIN, "/paste_aggiungi")
        await world.click(ADMIN, name, world.last_private(ADMIN))
        await world.say(ADMIN, "ritardo")
    await world.open_day(date(2026, 11, 27))
    info = world.topic("campo")[-2].text
    assert "Paste da portare" in info
    assert f"tg://user?id={MARIO.id}" in info and f"tg://user?id={LUCA.id}" in info


# --- /allenamento ------------------------------------------------------------------


@covers(
    LOOKUP,
    "Consultazione dell'allenamento di un giorno",
    "Allenamento oggi",
    "Data a due cifre",
    "Nessun allenamento",
)
async def test_lookup_today_two_digit_and_none(world: World) -> None:
    await world.add_recurring("gio 20:00-22:00 Parco Nord", place="45.5279,9.2019")
    world.at("2026-11-26 10:00")
    await world.say(MARIO, "/allenamento oggi", chat="group", thread="generale")
    text = world.topic("generale")[-1].text
    assert "20:00–22:00" in text and "Parco Nord" in text
    assert "query=45.5279,9.2019" in text
    await world.say(MARIO, "/allenamento 02/12/26")
    assert "Nessun allenamento mer 02/12/2026" in world.last_private(MARIO).text
    await world.say(MARIO, "/allenamento 03/12/26")
    assert "gio 03/12/2026" in world.last_private(MARIO).text


@covers(LOOKUP, "Consultazione dell'allenamento di un giorno", "Allenamento annullato")
async def test_lookup_cancelled(world: World) -> None:
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.cancel_session("03/12")
    await world.say(MARIO, "/allenamento 03/12/2026")
    assert "annullato" in world.last_private(MARIO).text


@covers(
    LOOKUP,
    "Consultazione dell'allenamento di un giorno",
    "Data oltre il calendario già pianificato",
    "Data fuori stagione",
)
async def test_lookup_beyond_horizon_and_season(world: World) -> None:
    await world.say(ADMIN, "/stagione 01/09/2026 31/12/2026")
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.say(MARIO, "/allenamento 17/12/2026")  # three weeks ahead, not materialized
    assert "20:00–22:00" in world.last_private(MARIO).text
    await world.say(MARIO, "/allenamento 07/01/2027")  # a Thursday after the season
    assert "Nessun allenamento" in world.last_private(MARIO).text


@covers(LOOKUP, "Formato non valido", "Senza argomenti", "Data inesistente", "Testo libero")
async def test_lookup_usage(world: World) -> None:
    for text in ("/allenamento", "/allenamento 31/02/2027", "/allenamento sabato"):
        await world.say(MARIO, text)
        reply = world.last_private(MARIO).text
        for form in ("oggi", "domani", "dd/mm/yy", "dd/mm/yyyy"):
            assert f"/allenamento {form}" in reply
