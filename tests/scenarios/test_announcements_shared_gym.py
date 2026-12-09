from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, GIULIA, GROUP_ID, LUCA, MARIO, OWNER, User, World

GYM = "gym-attendance"
SHARED = "Presenza condivisa con tag"
ANN = "announcements"
OWNER_REQ = "Annuncio dal creatore del bot"
TODAY = date(2026, 11, 26)

# Same Telegram accounts, now with a username.
MARIO_U = User(MARIO.id, MARIO.first_name, MARIO.last_name, "MarioR")
LUCA_U = User(LUCA.id, LUCA.first_name, LUCA.last_name, "luca_b")


async def _known(world: World) -> None:
    """Topics set, Mario and Luca known with their usernames (they voted, sent photos...)."""
    await world.setup_topics()
    world.at("2026-11-25 18:00")
    await world.photo(MARIO_U)
    await world.photo(LUCA_U)
    world.at("2026-11-26 18:00")


def _bot_posts(world: World, topic: str) -> list[str]:
    """What the bot wrote in a topic, without the /imposta_topic confirmations."""
    return [m.text for m in world.topic(topic) if not m.text.startswith("✅ Questo topic")]


def _replies(world: World) -> list[str]:
    return _bot_posts(world, "palestra")


@covers(GYM, SHARED, "Foto con due compagni taggati")
async def test_two_tagged_teammates(world: World) -> None:
    await _known(world)
    await world.photo(GIULIA, caption="allenamento con @marior e @LUCA_B")
    for user in (GIULIA, MARIO, LUCA):
        assert TODAY in await world.gym_days(user)
    (reply,) = _replies(world)
    assert "anche per" in reply and "Rossi Mario" in reply and "Bianchi Luca" in reply
    assert world.tg.calls_of("setMessageReaction")[-1].params["reaction"][0]["emoji"] == "🔥"


@covers(GYM, SHARED, "Taggato già presente")
async def test_tagged_already_present(world: World) -> None:
    await _known(world)
    await world.photo(MARIO_U)
    await world.photo(GIULIA, caption="con @marior")
    assert await world.gym_days(MARIO) == [date(2026, 11, 25), TODAY]
    assert _replies(world) == []


@covers(GYM, SHARED, "Seconda foto dell'autore con tag")
async def test_author_second_photo_still_tags(world: World) -> None:
    await _known(world)
    await world.photo(GIULIA)
    await world.photo(GIULIA, caption="ah c'era anche @luca_b", tags=(MARIO,))
    assert TODAY in await world.gym_days(LUCA)
    assert TODAY in await world.gym_days(MARIO)  # tagged without username
    assert await world.gym_days(GIULIA) == [TODAY]


@covers(GYM, SHARED, "Tag non riconosciuto")
async def test_unknown_tag(world: World) -> None:
    await _known(world)
    await world.photo(GIULIA, caption="con @sconosciuto e @test_team_bot")
    (reply,) = _replies(world)
    assert "@sconosciuto" in reply and "scrivere al bot" in reply
    assert "test_team_bot" not in reply
    assert await world.gym_days(GIULIA) == [TODAY]


@covers(GYM, SHARED, "Foto inoltrata con tag", "Tag in un altro topic")
async def test_forwarded_or_elsewhere_with_tags(world: World) -> None:
    await _known(world)
    await world.photo(GIULIA, forwarded=True, caption="con @marior")
    await world.photo(GIULIA, thread="generale", caption="con @marior")
    assert await world.gym_days(MARIO) == [date(2026, 11, 25)]
    assert await world.gym_days(GIULIA) == []


async def _draft(world: World, text: str = "Novità: ora c'è /mie_stats") -> None:
    await world.say(OWNER, "/annuncio")
    await world.say(OWNER, text)


@covers(ANN, OWNER_REQ, "Annuncio pubblicato")
async def test_owner_publishes(world: World) -> None:
    await world.setup_topics()
    await _draft(world)
    preview = world.last_private(OWNER)
    assert "Novità" in preview.text
    await world.click(OWNER, "Pubblica", preview)
    assert _bot_posts(world, "generale") == ["Novità: ora c&#x27;è /mie_stats"]
    assert "pubblicato" in world.last_private(OWNER).text


async def test_formatting_is_kept(world: World) -> None:
    await world.setup_topics()
    await world.say(OWNER, "/annuncio")
    content = {
        "text": "Nuovo comando & co",
        "entities": [{"type": "bold", "offset": 0, "length": 5}],
    }
    await world._process({"message": world._message(OWNER, "private", None, **content)})
    await world.click(OWNER, "Pubblica", world.last_private(OWNER))
    assert _bot_posts(world, "generale") == ["<b>Nuovo</b> comando &amp; co"]


@covers(ANN, OWNER_REQ, "Annuncio annullato")
async def test_owner_cancels(world: World) -> None:
    await world.setup_topics()
    await _draft(world)
    await world.click(OWNER, "Annulla", world.last_private(OWNER))
    assert _bot_posts(world, "generale") == []
    assert "annullato" in world.last_private(OWNER).text


@covers(ANN, OWNER_REQ, "Utente non autorizzato")
async def test_others_are_refused(world: World) -> None:
    await world.setup_topics()
    for user in (ADMIN, MARIO):
        await world.say(user, "/annuncio")
        assert "riservato" in world.last_private(user).text
        await world.say(user, "testo")
        assert "riservato" in world.last_private(user).text
    assert _bot_posts(world, "generale") == []


@covers(ANN, OWNER_REQ, "Comando nel gruppo")
async def test_command_in_group_is_ignored(world: World) -> None:
    await world.setup_topics()
    before = len(world.tg.calls)
    await world.say(OWNER, "/annuncio", chat="group", thread="generale")
    assert world.tg.calls[before:] == []


@covers(ANN, OWNER_REQ, "Creatore non configurato")
async def test_owner_not_configured(world: World) -> None:
    world.ctx.settings.owner_user_id = None
    await world.say(OWNER, "/annuncio")
    assert "riservato" in world.last_private(OWNER).text


@covers(ANN, OWNER_REQ, "Topic generale non configurato")
async def test_general_topic_missing(world: World) -> None:
    await _draft(world)
    await world.click(OWNER, "Pubblica", world.last_private(OWNER))
    assert "/imposta_topic generale" in world.last_private(OWNER).text
    assert all("Novità" not in m.text for m in world.tg.sent(GROUP_ID, any_thread=True))
