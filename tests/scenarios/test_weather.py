import httpx

from tests.scenarios.coverage import covers
from tests.scenarios.test_schedule import _forecast
from tests.scenarios.world import MARIO, World
from ultimate_bot.app import set_command_menus

LOOKUP = "training-lookup"
WEATHER = "Meteo dell'allenamento di un giorno"
MENU = "Menu dei comandi"


@covers(LOOKUP, WEATHER, "Meteo di oggi", "Nessun allenamento", "Formato non valido")
async def test_weather_today_none_and_usage(world: World) -> None:
    await world.add_recurring("gio 20:00-22:00 Parco Nord", place="45.5,9.2")
    world.at("2026-11-26 10:00")
    asked: list[httpx.Request] = []
    world.http_handler = lambda r: (asked.append(r), _forecast(r))[1]

    await world.say(MARIO, "/meteo", chat="group", thread="generale")
    text = world.topic("generale")[-1].text
    assert "20:00–22:00" in text and "Parco Nord" in text and "🌧️ 8°C, pioggia 70%" in text
    assert asked[-1].url.params["latitude"] == "45.5"

    await world.say(MARIO, "/meteo 02/12/26")
    assert "Nessun allenamento mer 02/12/2026" in world.last_private(MARIO).text
    await world.say(MARIO, "/meteo sabato")
    assert "/meteo domani" in world.last_private(MARIO).text


@covers(LOOKUP, WEATHER, "Luogo senza posizione", "Servizio meteo non raggiungibile")
async def test_weather_without_coords_or_service(world: World) -> None:
    await world.add_recurring("gio 20:00-22:00 Parco Nord", place="-")
    await world.add_recurring("ven 19:00-21:00 Palazzetto", place="45.5,9.2")
    world.at("2026-11-26 10:00")

    await world.say(MARIO, "/meteo oggi")
    assert "luogo senza posizione" in world.last_private(MARIO).text
    await world.say(MARIO, "/meteo domani")  # default handler answers 503
    text = world.last_private(MARIO).text
    assert "Palazzetto" in text and "previsione non disponibile" in text


def _menu(world: World, scope: str) -> list[str]:
    (call,) = [
        c
        for c in world.tg.calls
        if c.method == "setMyCommands" and c.params["scope"]["type"] == scope
    ]
    return [c["command"] for c in call.params["commands"]]


@covers(LOOKUP, MENU, "Menu in chat privata", "Menu nel gruppo")
async def test_command_menus(world: World) -> None:
    await set_command_menus(world.app.bot)
    private = _menu(world, "all_private_chats")
    assert {"meteo", "allenamento", "presenze", "ricorrenti"} <= set(private)
    group = _menu(world, "all_group_chats")
    assert {"meteo", "imposta_topic"} <= set(group) and "presenze" not in group
