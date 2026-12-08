from tests.scenarios.coverage import covers
from tests.scenarios.world import LUCA, MARIO, OTHER_GROUP_ID, World

ROSTER = "team-roster"
REQ = "Accesso al gruppo dopo la registrazione"


@covers(ROSTER, REQ, "Richiesta di un utente non registrato", "Registrazione completata")
async def test_unregistered_user_enters_after_registration(world: World) -> None:
    await world.join_request(MARIO)
    invite = world.last_private(MARIO)
    assert "registrati" in invite.text
    assert any("start=registrami" in b.get("url", "") for b in invite.buttons())
    assert world.tg.approved == []

    await world.click(MARIO, "Registrati", invite)  # deep link -> /start registrami
    await world.say(MARIO, "Mario")
    await world.say(MARIO, "Rossi")
    await world.say(MARIO, "15/03/1998")
    await world.click(MARIO, "No", world.last_private(MARIO))
    assert world.tg.approved == [MARIO.id]
    assert "Richiesta di accesso al gruppo approvata" in world.last_private(MARIO).text


@covers(ROSTER, REQ, "Utente già registrato")
async def test_registered_user_is_approved_at_once(world: World) -> None:
    await world.register(LUCA)
    await world.join_request(LUCA)
    assert world.tg.approved == [LUCA.id]


@covers(ROSTER, REQ, "Registrazione senza richiesta")
async def test_registration_without_request(world: World) -> None:
    await world.register(MARIO)
    reply = world.last_private(MARIO).text
    assert "Registrato" in reply and "Richiesta di accesso" not in reply
    assert world.tg.approved == []


async def test_join_request_of_other_group_is_ignored(world: World) -> None:
    await world.join_request(MARIO, chat_id=OTHER_GROUP_ID)
    assert world.private(MARIO) == [] and world.tg.approved == []
