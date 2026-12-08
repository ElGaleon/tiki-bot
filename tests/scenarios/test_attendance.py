from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, LUCA, MARIO, World

CAP = "field-attendance"
THU = date(2026, 11, 26)


async def _day(world: World, slot: str = "gio 20:00-22:00 Parco Nord") -> int:
    await world.setup_topics()
    for u in (MARIO, LUCA, GIULIA):
        await world.register(u)
    await world.add_recurring(slot)
    await world.open_day(THU)
    return (await world.only_session(THU)).id


@covers(CAP, "Apertura del sondaggio il giorno prima", "Giorno con allenamento")
@covers(CAP, "Meteo nel messaggio informativo", "Servizio meteo non raggiungibile")
@covers(
    CAP,
    "Formato del messaggio informativo",
    "Orario e luogo su righe diverse",
    "Luogo con coordinate",
)
async def test_poll_opens_without_weather_when_service_down(world: World) -> None:
    await _day(world)  # the default HTTP handler answers 503 to Open-Meteo
    info, poll = world.topic("campo")[-2:]
    assert "Allenamento di domani" in info.text and "Vota entro domani alle 15:00" in info.text
    maps = "https://www.google.com/maps/search/?api=1&query=45.5,9.2"
    assert f'\n🕗 20:00–22:00\n📍 <a href="{maps}">Parco Nord</a>\n' in info.text
    assert info.text.count("\n🌡️ previsione non disponibile\n") == 1  # weather line kept
    assert poll.poll is not None and not poll.poll["is_anonymous"]
    assert [o["text"] for o in poll.poll["options"]] == ["✅ Presente", "❌ Assente"]


@covers(CAP, "Apertura del sondaggio il giorno prima", "Giorno senza allenamento")
async def test_no_training_no_message(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    assert len(world.topic("campo")) == 1  # only the /imposta_topic confirmation


@covers(CAP, "Apertura del sondaggio il giorno prima", "Riavvio durante la finestra")
async def test_restart_in_window_sends_missing_poll(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    world.at("2026-11-26 09:00")  # the bot was down at 07:00
    await world.restart()
    assert len(world.tg.calls_of("sendPoll")) == 1


@covers(CAP, "Apertura del sondaggio il giorno prima", "Riavvio dopo le 16:00")
async def test_restart_after_16_sends_tomorrows_poll(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("ven 20:00-22:00 Parco Nord")
    world.at("2026-11-26 17:00")  # Thursday: the bot was down at 16:00
    await world.restart()
    (poll,) = world.tg.calls_of("sendPoll")
    assert "27/11" in str(poll)


@covers(CAP, "Apertura del sondaggio il giorno prima", "Allenamento extra per domani")
async def test_extra_for_tomorrow_gets_poll_now(world: World) -> None:
    await world.setup_topics()
    world.at("2026-11-26 18:00")
    await world.add_extra("27/11/2026 19:00-21:00 Parco Nord")
    info, poll = world.topic("campo")[-2:]
    assert "Allenamento di domani" in info.text and poll.poll is not None


@covers(CAP, "Conteggio delle risposte", "Cambio di risposta", "Voto ritirato")
async def test_answer_change_and_retract(world: World) -> None:
    sid = await _day(world)
    await world.present(MARIO, sid)
    await world.absent(MARIO, sid)
    assert await world.presence(sid) == {"Mario": False}
    await world.present(MARIO, sid)
    await world.vote(MARIO, sid, [])
    assert await world.presence(sid) == {}


@covers(CAP, "Correzioni degli admin prevalgono", "Voto dopo una correzione")
async def test_admin_override_beats_later_vote(world: World) -> None:
    sid = await _day(world)
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Mario", world.last_private(ADMIN))
    await world.absent(MARIO, sid)
    assert await world.presence(sid) == {"Mario": True}


@covers(CAP, "Ping ai non votanti alle 13:00", "Alcuni non hanno votato")
async def test_ping_mentions_non_voters(world: World) -> None:
    sid = await _day(world)
    await world.present(GIULIA, sid)
    await world.ping()
    ping = world.topic("campo")[-1].text
    assert f"tg://user?id={MARIO.id}" in ping and f"tg://user?id={LUCA.id}" in ping
    assert f"tg://user?id={GIULIA.id}" not in ping


@covers(CAP, "Ping ai non votanti alle 13:00", "Tutti hanno votato")
async def test_no_ping_when_everyone_voted(world: World) -> None:
    sid = await _day(world)
    for u in (MARIO, LUCA, GIULIA):
        await world.present(u, sid)
    before = len(world.topic("campo"))
    await world.ping()
    assert len(world.topic("campo")) == before


@covers(CAP, "Chiusura alle 15:00", "Chiusura")
async def test_close_at_three(world: World) -> None:
    sid = await _day(world)
    await world.close_poll()
    assert len(world.tg.calls_of("stopPoll")) == 1
    await world.present(MARIO, sid)  # too late
    assert await world.presence(sid) == {}


@covers(CAP, "Chiusura alle 15:00", "Riavvio dopo le 15:00")
async def test_restart_after_three_closes_poll(world: World) -> None:
    await _day(world)
    world.at("2026-11-26 16:00")
    await world.restart()
    assert len(world.tg.calls_of("stopPoll")) == 1


@covers(CAP, "Correzione presenze in chat privata", "Correzione dopo la chiusura")
async def test_correction_after_close_counts_in_stats(world: World) -> None:
    sid = await _day(world)
    await world.close_poll()
    world.at("2026-11-26 21:00")
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    await world.click(ADMIN, "Luca", world.last_private(ADMIN))
    assert await world.presence(sid) == {"Luca": True}
    await world.say(LUCA, "/classifica")
    assert "Bianchi Luca – 1/1" in world.last_private(LUCA).text
