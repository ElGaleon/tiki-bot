from tests.scenarios.world import ADMIN, MARIO, World


async def test_smoke_start_and_register(world: World) -> None:
    await world.say(MARIO, "/start")
    assert "/registrami" in world.last_private(MARIO).text
    await world.register(MARIO)
    assert "Mario" in world.last_private(MARIO).text


async def test_clock_is_frozen(world: World) -> None:
    from ultimate_bot.core.timeutil import now, today

    world.at("2026-12-01 07:00")
    assert now().hour == 7 and str(today()) == "2026-12-01"


async def test_admin_flow_creates_recurring(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("mar 20:00-22:00 Parco Nord")
    assert "Ricorrenza salvata" in world.last_private(ADMIN).text
