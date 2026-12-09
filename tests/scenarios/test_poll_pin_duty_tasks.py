from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.world import GROUP_ID, MARIO, World
from ultimate_bot.features.equipment.service import DUTIES

THU = date(2026, 11, 26)
PIN = "Sondaggio fissato fino alla chiusura"


async def _poll(world: World) -> int:
    await world.setup_topics()
    await world.register(MARIO)
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    await world.open_day(THU)
    training = await world.only_session(THU)
    assert training.poll_message_id is not None
    return training.poll_message_id


@covers("field-attendance", PIN, "Sondaggio aperto", "Sondaggio chiuso")
async def test_poll_pinned_until_close(world: World) -> None:
    message_id = await _poll(world)
    pin = world.tg.calls_of("pinChatMessage")[-1].params
    assert pin["disable_notification"] is True
    assert world.tg.pinned == {(GROUP_ID, message_id)}
    await world.close_poll()
    assert world.tg.pinned == set()


@covers("field-attendance", PIN, "Allenamento annullato")
async def test_cancel_unpins_poll(world: World) -> None:
    await _poll(world)
    await world.cancel_session("26/11")
    assert world.tg.pinned == set()


@covers("equipment-duty", "Compiti dei responsabili materiale", "Responsabili alla chiusura")
async def test_duty_message_lists_tasks(world: World) -> None:
    await _poll(world)
    await world.present(MARIO, (await world.only_session(THU)).id)
    await world.close_poll()
    text = world.topic("campo")[-1].text
    assert "Responsabili materiale" in text and "Compiti responsabili materiale" in text
    assert all(duty in text for duty in DUTIES)
