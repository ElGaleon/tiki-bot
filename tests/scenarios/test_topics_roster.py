import logging
from datetime import date

import pytest

from tests.scenarios.coverage import covers
from tests.scenarios.world import (
    ADMIN,
    GROUP_ID,
    LUCA,
    MARIO,
    OTHER_GROUP_ID,
    STRANGER,
    THREADS,
    World,
)  # fmt: skip
from ultimate_bot.config import ADMIN_CACHE_TTL_SECONDS

TOPICS = "group-topics"
ROSTER = "team-roster"


@covers(TOPICS, "Gruppo unico configurato", "Bot aggiunto a un altro gruppo")
async def test_other_group_is_ignored(world: World) -> None:
    await world.say(ADMIN, "/imposta_topic campo", chat=OTHER_GROUP_ID)
    await world.say(MARIO, "/classifica", chat=OTHER_GROUP_ID)
    await world.say(MARIO, "/allenamento oggi", chat=OTHER_GROUP_ID)
    assert world.tg.sent(OTHER_GROUP_ID, any_thread=True) == []
    assert await world.topic_thread("campo") is None
    assert await world.player(MARIO) is None


@covers(
    TOPICS,
    "Associazione dei topic",
    "Admin imposta il topic palestra",
    "Admin imposta il topic passaggi",
)
async def test_admin_binds_topics(world: World) -> None:
    for role in ("palestra", "passaggi"):
        await world.say(ADMIN, f"/imposta_topic {role}", chat="group", thread=role)
        assert await world.topic_thread(role) == THREADS[role]
        assert role in world.topic(role)[-1].text  # confirmed in that topic


@covers(TOPICS, "Associazione dei topic", "Ruolo non valido")
async def test_invalid_role(world: World) -> None:
    await world.say(ADMIN, "/imposta_topic piscina", chat="group", thread="campo")
    reply = world.topic("campo")[-1].text
    assert all(r in reply for r in ("campo", "palestra", "generale", "passaggi"))
    assert await world.topic_thread("piscina") is None


@covers(TOPICS, "Associazione dei topic", "Non admin")
async def test_non_admin_cannot_bind(world: World) -> None:
    await world.say(MARIO, "/imposta_topic campo", chat="group", thread="campo")
    assert "riservato" in world.topic("campo")[-1].text
    assert await world.topic_thread("campo") is None


@covers(TOPICS, "Topic mancante", "Topic campo non configurato all'apertura del sondaggio")
async def test_missing_field_topic(world: World, caplog: pytest.LogCaptureFixture) -> None:
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    with caplog.at_level(logging.WARNING):
        await world.open_day(date(2026, 11, 26))
    assert world.tg.calls_of("sendPoll") == []
    assert "Topic 'campo' not configured" in caplog.text


@covers(ROSTER, "Registrazione in chat privata", "Registrazione completa")
async def test_full_registration(world: World) -> None:
    await world.register(MARIO, "Mario", "Rossi", "15/03/1998")
    player = await world.player(MARIO)
    assert player is not None and player.registered and player.birthdate == date(1998, 3, 15)
    assert "Registrato" in world.last_private(MARIO).text


@covers(ROSTER, "Registrazione in chat privata", "Comando lanciato nel gruppo")
async def test_register_in_group_gives_private_link(world: World) -> None:
    await world.say(MARIO, "/registrami", chat="group", thread="generale")
    reply = world.topic("generale")[-1]
    assert any("start=registrami" in b.get("url", "") for b in reply.buttons())
    await world.say(MARIO, "Mario", chat="group", thread="generale")  # not a conversation here
    assert await world.player(MARIO) is None


@covers(ROSTER, "Registrazione in chat privata", "Nuova registrazione aggiorna i dati")
@covers(
    ROSTER, "Giocatori non registrati", "Voto di utente sconosciuto", "Registrazione successiva"
)
async def test_unknown_voter_then_registration_keeps_history(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(date(2026, 11, 26))
    training = await world.only_session(date(2026, 11, 26))
    await world.present(STRANGER, training.id)
    stranger = await world.player(STRANGER)
    assert stranger is not None and not stranger.registered
    assert await world.presence(training.id) == {"Ugo": True}

    await world.register(STRANGER, "Ugo", "Sconosciuto", "01/01/1990")
    await world.register(STRANGER, "Hugo", "Noto", "02/02/1991")
    again = await world.player(STRANGER)
    assert again is not None and again.id == stranger.id and again.registered
    assert (again.first_name, again.birthdate) == ("Hugo", date(1991, 2, 2))
    assert await world.presence(training.id) == {"Hugo": True}


@covers(ROSTER, "Validazione dati di registrazione", "Data non valida")
async def test_invalid_birthdate(world: World) -> None:
    await world.say(MARIO, "/registrami")
    await world.say(MARIO, "Mario")
    await world.say(MARIO, "Rossi")
    await world.say(MARIO, "31/02/1998")
    assert "Riprova" in world.last_private(MARIO).text
    assert await world.player(MARIO) is None
    await world.say(MARIO, "15/03/1998")
    await world.click(MARIO, "No", world.last_private(MARIO))
    assert await world.player(MARIO) is not None


@covers(
    ROSTER,
    "Coach e capitani coincidono con gli admin del gruppo",
    "Non admin usa un comando riservato",
)
async def test_non_admin_command_refused(world: World) -> None:
    await world.say(LUCA, "/presenze")
    assert "riservato a coach e capitani" in world.last_private(LUCA).text


@covers(
    ROSTER,
    "Coach e capitani coincidono con gli admin del gruppo",
    "Admin perde i permessi durante una correzione",
)
async def test_admin_removed_mid_correction(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(date(2026, 11, 26))
    training = await world.only_session(date(2026, 11, 26))
    await world.present(MARIO, training.id)
    await world.say(ADMIN, "/presenze")
    await world.click(ADMIN, "26/11", world.last_private(ADMIN))
    picker = world.last_private(ADMIN)

    world.tg.admins = []  # demoted in the group
    world.at(world.clock.current.replace(minute=0, hour=8))  # cache expired
    await world.click(ADMIN, "Mario", picker)
    assert "riservato" in world.last_alert()
    assert await world.presence(training.id) == {"Mario": True}


@covers(ROSTER, "Modifica dati giocatore da parte degli admin", "Admin imposta un compleanno")
async def test_admin_sets_birthday_used_for_wishes(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(date(2026, 11, 26))
    await world.present(STRANGER, (await world.only_session(date(2026, 11, 26))).id)
    await world.say(ADMIN, "/giocatori")
    await world.click(ADMIN, "Ugo", world.last_private(ADMIN))
    await world.click(ADMIN, "Data di nascita", world.last_private(ADMIN))
    await world.say(ADMIN, "02/07/2000")
    player = await world.player(STRANGER)
    assert player is not None and player.birthdate == date(2000, 7, 2)

    world.at("2027-07-02 09:00")
    await world.run_job("birthdays")
    assert "Tanti auguri" in world.topic("generale")[-1].text
    assert f"tg://user?id={STRANGER.id}" in world.topic("generale")[-1].text


assert ADMIN_CACHE_TTL_SECONDS < 3600  # the demotion test moves the clock by one hour
assert GROUP_ID < 0
