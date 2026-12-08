"""One layout for every training message: time, place and weather on their own lines."""

from datetime import date

from tests.scenarios.coverage import covers
from tests.scenarios.test_schedule import _forecast
from tests.scenarios.world import MARIO, World

THU = date(2026, 11, 26)
FORMAT = "Formato del messaggio informativo"
LOOKUP = "Consultazione dell'allenamento di un giorno"
MAPS = "https://www.google.com/maps/search/?api=1&query=45.5,9.2"


def _block(text: str) -> str:
    """The time/place/weather lines of a single-training message."""
    lines = text.split("\n")
    i = next(n for n, line in enumerate(lines) if line.startswith("🕗"))
    return "\n".join(lines[i : i + 3])


@covers("training-lookup", LOOKUP, "Allenamento oggi", "Stesso formato del sondaggio")
async def test_lookup_matches_poll_message(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    world.http_handler = _forecast
    await world.open_day(THU)
    info = world.topic("campo")[-2]

    await world.say(MARIO, "/allenamento oggi")
    answer = world.last_private(MARIO).text
    expected = f'🕗 20:00–22:00\n📍 <a href="{MAPS}">Parco Nord</a>\n🌧️ 8°C, pioggia 70%'
    assert _block(info.text) == expected
    assert _block(answer) == expected


@covers("field-attendance", FORMAT, "Variazione di orario")
async def test_variation_notice_uses_same_layout(world: World) -> None:
    await world.setup_topics()
    await world.add_recurring("gio 20:00-22:00 Parco Nord")
    world.http_handler = _forecast
    await world.open_day(THU)
    world.at("2026-11-26 10:00")

    await world.edit_session("26/11", "21:00-23:00")

    notice = world.topic("campo")[-1].text
    assert notice.startswith("⚠️ <b>Variazione allenamento gio 26/11/2026</b>\n")
    assert _block(notice) == (
        f'🕗 21:00–23:00\n📍 <a href="{MAPS}">Parco Nord</a>\n🌧️ 8°C, pioggia 70%'
    )
