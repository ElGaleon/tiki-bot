import pytest
from telegram.error import BadRequest, NetworkError

from tests.scenarios.world import GROUP_ID, THREADS, World


async def test_send_edit_and_not_modified(world: World) -> None:
    bot = world.app.bot
    sent = await bot.send_message(GROUP_ID, "ciao", message_thread_id=THREADS["campo"])
    stored = world.tg.last(GROUP_ID, THREADS["campo"])
    assert stored.message_id == sent.message_id and stored.text == "ciao"
    await bot.edit_message_text("ciao 2", GROUP_ID, sent.message_id)
    assert stored.text == "ciao 2" and stored.history == ["ciao"]
    with pytest.raises(BadRequest, match="not modified"):
        await bot.edit_message_text("ciao 2", GROUP_ID, sent.message_id)


async def test_unknown_method_fails_loudly(world: World) -> None:
    with pytest.raises(NetworkError):
        await world.app.bot.send_dice(GROUP_ID)
    assert [c.method for c in world.tg.unknown] == ["sendDice"]
    world.tg.unknown.clear()  # expected here; the fixture fails on leftovers
