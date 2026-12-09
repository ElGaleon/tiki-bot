from tests.scenarios.coverage import covers
from tests.scenarios.world import ADMIN, MARIO, STRANGER, World

ROSTER = "team-roster"
REQ = "Stato delle registrazioni"


@covers(ROSTER, REQ, "Admin controlla le registrazioni")
async def test_admin_sees_who_registered(world: World) -> None:
    await world.setup_topics()
    await world.register(MARIO)
    await world.photo(STRANGER)  # known to the bot, never registered
    await world.say(ADMIN, "/registrazioni")
    done, missing = world.last_private(ADMIN).text.split("Non registrati")
    assert "Registrati (1)" in done and "Rossi Mario" in done
    assert "(1)" in missing and f"tg://user?id={STRANGER.id}" in missing
    assert "Rossi" not in missing


@covers(ROSTER, REQ, "Non admin")
async def test_non_admin_cannot_list(world: World) -> None:
    await world.register(MARIO)
    await world.say(MARIO, "/registrazioni")
    reply = world.last_private(MARIO).text
    assert "riservato" in reply and "Registrati" not in reply
